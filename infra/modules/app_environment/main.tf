# One application environment (staging or production) on the shared platform: its database and
# login, its secrets, the Flutter web app on Static Web Apps and the API on Container Apps.
# Resources that need role assignments were already created by the platform root
# (environment_foundation), so this module runs with the pipeline's limited identity.

module "naming" {
  source         = "../naming"
  project        = var.project
  workload       = var.environment
  location_short = var.location_short
  suffix         = var.suffix
  extra_tags     = var.extra_tags
}

locals {
  app_environment = var.environment == "prod" ? "production" : var.environment # the API's SC_ENV
  database_name   = "${var.project}_${var.environment}"
  database_role   = "${var.project}_${var.environment}_app"
  web_origin      = "https://${azurerm_static_web_app.web.default_host_name}"
  cors_origins    = join(",", concat([local.web_origin], var.extra_cors_origins))
}

# --------------------------------------------------------------------------- database

resource "random_password" "database" {
  length      = 40
  special     = false # goes into a connection string unescaped
  min_upper   = 2
  min_lower   = 2
  min_numeric = 2
}

resource "postgresql_role" "app" {
  name     = local.database_role
  login    = true
  password = random_password.database.result
}

resource "postgresql_database" "app" {
  name              = local.database_name
  owner             = postgresql_role.app.name
  encoding          = "UTF8"
  lc_collate        = "en_US.utf8"
  lc_ctype          = "en_US.utf8"
  connection_limit  = -1
  allow_connections = true
}

# --------------------------------------------------------------------------- secrets

resource "random_password" "signing_secret" {
  length  = 64
  special = false
}

resource "azurerm_key_vault_secret" "signing_secret" {
  name            = "sc-secret"
  value           = random_password.signing_secret.result
  key_vault_id    = var.key_vault_id
  content_type    = "text/plain"
  expiration_date = var.secret_expiration_date
}

resource "azurerm_key_vault_secret" "database_url" {
  name            = "database-url"
  value           = "postgresql://${postgresql_role.app.name}:${random_password.database.result}@${var.postgres_fqdn}:5432/${postgresql_database.app.name}?sslmode=require"
  key_vault_id    = var.key_vault_id
  content_type    = "text/uri"
  expiration_date = var.secret_expiration_date
}

resource "random_password" "event_grid_key" {
  length  = 40
  special = false # goes into the webhook URL's query string
}

resource "azurerm_key_vault_secret" "iothub_connection_string" {
  name            = "iothub-connection-string"
  value           = var.iot_hub_connection_string
  key_vault_id    = var.key_vault_id
  content_type    = "text/plain"
  expiration_date = var.secret_expiration_date
}

resource "azurerm_key_vault_secret" "event_grid_key" {
  name            = "eventgrid-key"
  value           = random_password.event_grid_key.result
  key_vault_id    = var.key_vault_id
  content_type    = "text/plain"
  expiration_date = var.secret_expiration_date
}

# --------------------------------------------------------------------------- web app

resource "azurerm_static_web_app" "web" {
  name                = module.naming.names.static_web_app
  resource_group_name = var.resource_group_name
  location            = var.static_web_app_location
  sku_tier            = "Free"
  sku_size            = "Free"
  tags                = module.naming.tags
}

# --------------------------------------------------------------------------- API

resource "azurerm_container_app" "api" {
  name                         = module.naming.names.container_app
  resource_group_name          = var.resource_group_name
  container_app_environment_id = var.container_apps_environment_id
  revision_mode                = "Single"
  tags                         = module.naming.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [var.api_identity_id]
  }

  registry {
    server   = var.container_registry_login_server
    identity = var.api_identity_id
  }

  secret {
    name                = "sc-secret"
    identity            = var.api_identity_id
    key_vault_secret_id = azurerm_key_vault_secret.signing_secret.versionless_id
  }

  secret {
    name                = "database-url"
    identity            = var.api_identity_id
    key_vault_secret_id = azurerm_key_vault_secret.database_url.versionless_id
  }

  secret {
    name                = "iothub-connection-string"
    identity            = var.api_identity_id
    key_vault_secret_id = azurerm_key_vault_secret.iothub_connection_string.versionless_id
  }

  secret {
    name                = "eventgrid-key"
    identity            = var.api_identity_id
    key_vault_secret_id = azurerm_key_vault_secret.event_grid_key.versionless_id
  }

  ingress {
    external_enabled           = true
    target_port                = 8000
    transport                  = "auto"
    allow_insecure_connections = false

    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  template {
    min_replicas = var.min_replicas
    max_replicas = var.max_replicas

    container {
      name   = "api"
      image  = var.api_image
      cpu    = var.cpu
      memory = var.memory

      env {
        name  = "SC_ENV"
        value = local.app_environment
      }

      env {
        name  = "SC_CORS_ORIGINS"
        value = local.cors_origins
      }

      env {
        name        = "SC_IOTHUB_CONNECTION_STRING"
        secret_name = "iothub-connection-string"
      }

      env {
        name  = "SC_IOTHUB_DEVICE_PREFIX"
        value = var.environment
      }

      env {
        name        = "SC_EVENTGRID_KEY"
        secret_name = "eventgrid-key"
      }

      env {
        name        = "SC_SECRET"
        secret_name = "sc-secret"
      }

      env {
        name        = "DATABASE_URL"
        secret_name = "database-url"
      }

      startup_probe {
        transport               = "HTTP"
        path                    = "/api/health"
        port                    = 8000
        interval_seconds        = 5
        failure_count_threshold = 12
      }

      liveness_probe {
        transport               = "HTTP"
        path                    = "/api/health"
        port                    = 8000
        interval_seconds        = 30
        failure_count_threshold = 3
      }

      readiness_probe {
        transport               = "HTTP"
        path                    = "/api/health"
        port                    = 8000
        interval_seconds        = 10
        failure_count_threshold = 3
      }
    }

    http_scale_rule {
      name                = "http-concurrency"
      concurrent_requests = "50"
    }
  }

  lifecycle {
    # The deploy pipeline rolls out new images (by digest); Terraform owns everything else.
    ignore_changes = [template[0].container[0].image]
  }
}

# --------------------------------------------------------------------------- IoT Hub events

# Event Grid checks the webhook when the subscription is created, so the API must be answering
# first: give a newly created revision time to start.
resource "time_sleep" "api_ready" {
  depends_on      = [azurerm_container_app.api]
  create_duration = "90s"
}

# Telemetry and connect/disconnect events of this environment's devices only
# (device ids start with "<environment>-" on the shared hub).
resource "azurerm_eventgrid_system_topic_event_subscription" "iot" {
  name                  = "iot-to-api-${var.environment}"
  system_topic          = var.iot_events_topic_name
  resource_group_name   = var.platform_resource_group_name
  event_delivery_schema = "EventGridSchema"
  included_event_types = [
    "Microsoft.Devices.DeviceTelemetry",
    "Microsoft.Devices.DeviceConnected",
    "Microsoft.Devices.DeviceDisconnected",
  ]

  subject_filter {
    subject_begins_with = "devices/${var.environment}-"
  }

  webhook_endpoint {
    url                               = "https://${azurerm_container_app.api.ingress[0].fqdn}/api/iot/events?key=${random_password.event_grid_key.result}"
    max_events_per_batch              = 10
    preferred_batch_size_in_kilobytes = 64
  }

  retry_policy {
    max_delivery_attempts = 5
    event_time_to_live    = 10 # minutes: a spot state older than that is not worth delivering
  }

  depends_on = [time_sleep.api_ready]
}

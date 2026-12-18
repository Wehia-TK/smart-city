mock_provider "azurerm" {
  mock_resource "azurerm_static_web_app" {
    defaults = {
      default_host_name = "lively-sand-0123.azurestaticapps.net"
    }
  }

  mock_resource "azurerm_key_vault_secret" {
    defaults = {
      versionless_id = "https://kv-sc-stg-neu-ab12.vault.azure.net/secrets/mock"
    }
  }
}
mock_provider "postgresql" {}
mock_provider "time" {}
mock_provider "random" {}

variables {
  project                         = "sc"
  environment                     = "staging"
  location_short                  = "neu"
  suffix                          = "ab12"
  resource_group_name             = "rg-sc-staging-neu"
  container_apps_environment_id   = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-sc-platform-neu/providers/Microsoft.App/managedEnvironments/cae-sc-platform-neu"
  container_registry_login_server = "acrscplatformneuab12.azurecr.io"
  api_identity_id                 = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-sc-staging-neu/providers/Microsoft.ManagedIdentity/userAssignedIdentities/id-sc-api-staging"
  key_vault_id                    = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-sc-staging-neu/providers/Microsoft.KeyVault/vaults/kv-sc-stg-neu-ab12"
  postgres_fqdn                   = "psql-sc-platform-neu-ab12.postgres.database.azure.com"
  iot_hub_connection_string       = "HostName=iot-sc-platform-neu-ab12.azure-devices.net;SharedAccessKeyName=api-service;SharedAccessKey=c2VjcmV0"
  iot_events_topic_name           = "iot-sc-platform-neu-ab12-events"
  platform_resource_group_name    = "rg-sc-platform-neu"
  api_image                       = "acrscplatformneuab12.azurecr.io/smart-compound-api:0123abcd"
  min_replicas                    = 0
}

run "staging_api_and_database" {
  command = apply # mock apply, so computed values like the web host name are known

  assert {
    condition     = azurerm_container_app.api.name == "ca-sc-api-staging" && azurerm_container_app.api.template[0].min_replicas == 0
    error_message = "staging must scale to zero"
  }

  assert {
    condition     = postgresql_database.app.name == "sc_staging" && postgresql_database.app.owner == "sc_staging_app"
    error_message = "each environment gets its own database owned by its own login"
  }

  assert {
    condition     = one([for e in azurerm_container_app.api.template[0].container[0].env : e.value if e.name == "SC_CORS_ORIGINS"]) == "https://lively-sand-0123.azurestaticapps.net"
    error_message = "the API must only allow its own web app"
  }

  assert {
    condition     = one([for e in azurerm_container_app.api.template[0].container[0].env : e.secret_name if e.name == "DATABASE_URL"]) == "database-url"
    error_message = "the database URL must come from a Key Vault secret, not a plain value"
  }
}

run "iot_events_only_for_this_environment" {
  command = apply

  assert {
    condition     = azurerm_eventgrid_system_topic_event_subscription.iot.subject_filter[0].subject_begins_with == "devices/staging-"
    error_message = "the subscription must only take this environment's devices"
  }

  assert {
    condition     = one([for e in azurerm_container_app.api.template[0].container[0].env : e.value if e.name == "SC_IOTHUB_DEVICE_PREFIX"]) == "staging"
    error_message = "the API must use the same device prefix"
  }

  assert {
    condition     = one([for e in azurerm_container_app.api.template[0].container[0].env : e.secret_name if e.name == "SC_IOTHUB_CONNECTION_STRING"]) == "iothub-connection-string"
    error_message = "the hub connection string must come from Key Vault"
  }
}

run "production_says_production_to_the_api" {
  command = apply

  variables {
    environment  = "prod"
    min_replicas = 1
  }

  assert {
    condition     = one([for e in azurerm_container_app.api.template[0].container[0].env : e.value if e.name == "SC_ENV"]) == "production"
    error_message = "the API's SC_ENV must be production"
  }
}

run "rejects_images_from_other_registries" {
  command = plan

  variables {
    api_image = "docker.io/library/nginx:latest"
  }

  expect_failures = [var.api_image]
}

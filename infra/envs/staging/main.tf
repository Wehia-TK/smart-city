# Environment root: thin wrapper around modules/app_environment. staging/ and prod/ differ only in
# backend.hcl and terraform.tfvars; the code is identical on purpose.

data "terraform_remote_state" "platform" {
  backend = "azurerm"
  config = {
    resource_group_name  = var.state_resource_group_name
    storage_account_name = var.state_storage_account_name
    container_name       = "tfstate"
    key                  = "platform.tfstate"
    use_azuread_auth     = true
  }
}

locals {
  platform   = data.terraform_remote_state.platform.outputs
  foundation = local.platform.environments[var.environment]
}

data "azurerm_key_vault_secret" "postgres_admin_password" {
  name         = local.platform.postgres_admin_password_secret_name
  key_vault_id = local.platform.platform_key_vault_id
}

# Creates the environment's database role and database. Needs network access to the server:
# operators are allowed by the platform firewall; the pipeline opens it for the runner's IP.
provider "postgresql" {
  host            = local.platform.postgres_fqdn
  port            = 5432
  database        = "postgres"
  username        = local.platform.postgres_administrator_login
  password        = data.azurerm_key_vault_secret.postgres_admin_password.value
  sslmode         = "require"
  superuser       = false # Azure's administrator is not a PostgreSQL superuser
  connect_timeout = 15
}

module "app" {
  source = "../../modules/app_environment"

  project                         = var.project
  environment                     = var.environment
  location_short                  = local.platform.location_short
  suffix                          = local.platform.suffix
  resource_group_name             = local.foundation.resource_group_name
  key_vault_id                    = local.foundation.key_vault_id
  api_identity_id                 = local.foundation.api_identity_id
  container_apps_environment_id   = local.platform.container_apps_environment_id
  container_registry_login_server = local.platform.container_registry_login_server
  postgres_fqdn                   = local.platform.postgres_fqdn
  iot_hub_connection_string       = local.platform.iot_hub_service_connection_string
  iot_events_topic_name           = local.platform.iot_events_topic_name
  platform_resource_group_name    = local.platform.platform_resource_group_name
  api_image                       = var.api_image
  min_replicas                    = var.min_replicas
  max_replicas                    = var.max_replicas
  extra_cors_origins              = var.extra_cors_origins
}

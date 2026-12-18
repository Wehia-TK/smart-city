# Everything an environment needs that requires the right to grant access: its resource group,
# Key Vault, the API's managed identity and the GitHub deploy identity, with their roles.
# Created by the platform root (applied by an operator), so the environment roots, which run
# in the pipeline, never need permission to assign roles (ADR 0009, ADR 0010).

module "naming" {
  source         = "../naming"
  project        = var.project
  workload       = var.environment
  location_short = var.location_short
  suffix         = var.suffix
  extra_tags     = var.extra_tags
}

resource "azurerm_resource_group" "this" {
  name     = module.naming.names.resource_group
  location = var.location
  tags     = module.naming.tags
}

# The API runs as this identity: it pulls its image and reads its own secrets, nothing else.
resource "azurerm_user_assigned_identity" "api" {
  name                = module.naming.names.user_assigned_identity
  resource_group_name = azurerm_resource_group.this.name
  location            = var.location
  tags                = module.naming.tags
}

resource "azurerm_role_assignment" "api_acr_pull" {
  scope                = var.container_registry_id
  role_definition_name = "AcrPull"
  principal_id         = azurerm_user_assigned_identity.api.principal_id
  principal_type       = "ServicePrincipal"
}

module "deploy_identity" {
  source             = "../github_oidc"
  display_name       = module.naming.names.github_app
  github_repository  = var.github_repository
  github_environment = var.github_environment
  role_assignments = {
    # its own resources
    environment = { role = "Contributor", scope = azurerm_resource_group.this.id }
    # push images; create its app in the shared environment; open the database firewall for the runner
    registry          = { role = "AcrPush", scope = var.container_registry_id }
    apps_environment  = { role = "Contributor", scope = var.container_apps_environment_id }
    postgres_firewall = { role = "Contributor", scope = var.postgres_server_id }
    # read shared resources and the database administrator password, read and write its state
    platform_reader   = { role = "Reader", scope = var.platform_resource_group_id }
    postgres_password = { role = "Key Vault Secrets User", scope = var.platform_key_vault_id }
    iot_events        = { role = "EventGrid EventSubscription Contributor", scope = var.iot_events_topic_id }
    terraform_state   = { role = "Storage Blob Data Contributor", scope = var.state_container_id }
  }
}

module "key_vault" {
  source              = "../key_vault"
  name                = module.naming.names.key_vault
  resource_group_name = azurerm_resource_group.this.name
  location            = var.location
  tags                = module.naming.tags
  secrets_officers = {
    operator = var.operator_object_id
    deploy   = module.deploy_identity.principal_id
  }
  secrets_users = {
    api = azurerm_user_assigned_identity.api.principal_id
  }
}

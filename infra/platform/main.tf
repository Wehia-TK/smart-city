# Shared platform for staging and production (ADR 0010), plus each environment's foundation:
# resource group, Key Vault, API identity and GitHub deploy identity with their roles.
# Applied by an operator, never by the pipeline, because it grants access.

data "azurerm_client_config" "current" {}

resource "random_string" "suffix" {
  length  = 4
  upper   = false
  special = false
}

module "naming" {
  source         = "../modules/naming"
  project        = var.project
  workload       = "platform"
  location_short = var.location_short
  suffix         = random_string.suffix.result
}

locals {
  tags               = module.naming.tags
  operator_object_id = coalesce(var.operator_object_id, data.azurerm_client_config.current.object_id)
  state_container_id = "/subscriptions/${data.azurerm_client_config.current.subscription_id}/resourceGroups/${var.state_resource_group_name}/providers/Microsoft.Storage/storageAccounts/${var.state_storage_account_name}/blobServices/default/containers/${var.state_container_name}"

  # Azure name => GitHub environment name (case-sensitive, as created in GitHub)
  environments = {
    staging = "staging"
    prod    = "Production"
  }
}

resource "azurerm_resource_group" "platform" {
  name     = module.naming.names.resource_group
  location = var.location
  tags     = local.tags
}

module "log_analytics" {
  source                    = "../modules/log_analytics"
  name                      = module.naming.names.log_analytics
  application_insights_name = module.naming.names.application_insights
  resource_group_name       = azurerm_resource_group.platform.name
  location                  = var.location
  daily_quota_gb            = var.log_daily_quota_gb
  tags                      = local.tags
}

module "container_registry" {
  source              = "../modules/container_registry"
  name                = module.naming.names.container_registry
  resource_group_name = azurerm_resource_group.platform.name
  location            = var.location
  tags                = local.tags
}

module "container_apps_env" {
  source                     = "../modules/container_apps_env"
  name                       = module.naming.names.container_apps_environment
  resource_group_name        = azurerm_resource_group.platform.name
  location                   = var.location
  log_analytics_workspace_id = module.log_analytics.workspace_id
  tags                       = local.tags
}

module "key_vault" {
  source              = "../modules/key_vault"
  name                = module.naming.names.key_vault
  resource_group_name = azurerm_resource_group.platform.name
  location            = var.location
  tags                = local.tags
  secrets_officers = {
    operator = local.operator_object_id
  }
}

module "postgres" {
  source                = "../modules/postgres_server"
  name                  = module.naming.names.postgres_server
  resource_group_name   = azurerm_resource_group.platform.name
  location              = var.location
  postgres_version      = var.postgres_version
  operator_ip_addresses = var.operator_ip_addresses
  key_vault_id          = module.key_vault.id
  tags                  = local.tags
}

module "iot_hub" {
  source              = "../modules/iot_hub"
  name                = module.naming.names.iot_hub
  resource_group_name = azurerm_resource_group.platform.name
  location            = var.location
  sku_name            = var.iot_hub_sku
  tags                = local.tags
}

module "dns_zone" {
  source              = "../modules/dns_zone"
  count               = var.domain_name == null ? 0 : 1
  domain_name         = var.domain_name
  resource_group_name = azurerm_resource_group.platform.name
  tags                = local.tags
}

module "budget" {
  source = "../modules/budget"
  name   = module.naming.names.budget
  amount = var.monthly_budget
}

module "environment" {
  source   = "../modules/environment_foundation"
  for_each = local.environments

  project                       = var.project
  environment                   = each.key
  github_environment            = each.value
  github_repository             = var.github_repository
  location                      = var.location
  location_short                = var.location_short
  suffix                        = random_string.suffix.result
  operator_object_id            = local.operator_object_id
  container_registry_id         = module.container_registry.id
  container_apps_environment_id = module.container_apps_env.id
  postgres_server_id            = module.postgres.id
  platform_resource_group_id    = azurerm_resource_group.platform.id
  platform_key_vault_id         = module.key_vault.id
  iot_events_topic_id           = module.iot_hub.events_topic_id
  state_container_id            = local.state_container_id
}

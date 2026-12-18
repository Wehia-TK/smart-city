# One consumption-plan Container Apps environment shared by staging and production (ADR 0010).
# Consumption only: billed per second of use, scale to zero, no dedicated workload profiles.

resource "azurerm_container_app_environment" "this" {
  name                       = var.name
  resource_group_name        = var.resource_group_name
  location                   = var.location
  log_analytics_workspace_id = var.log_analytics_workspace_id
  tags                       = var.tags
}

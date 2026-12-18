# Public DNS zone for the project's domain. Not used yet: the platform creates it only when
# var.domain_name is set (decision 2026-12-18: start on Azure's default host names). Records for
# the apps are added by each environment root once a domain exists.

resource "azurerm_dns_zone" "this" {
  name                = var.domain_name
  resource_group_name = var.resource_group_name
  tags                = var.tags
}

# Private image registry. Images are pulled with managed identities and pushed by the pipeline's
# OIDC identity; the admin user stays disabled.

resource "azurerm_container_registry" "this" {
  name                          = var.name
  resource_group_name           = var.resource_group_name
  location                      = var.location
  sku                           = var.sku
  admin_enabled                 = false
  anonymous_pull_enabled        = false
  public_network_access_enabled = true # Basic SKU has no private endpoints; access is RBAC-only
  tags                          = var.tags
}

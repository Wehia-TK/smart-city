# Key Vault in RBAC mode (no access policies). Roles are granted here so the vault's ID is only
# handed out once its readers and writers can use it: secrets written right after creation
# would otherwise fail while the role assignment propagates.

data "azurerm_client_config" "current" {}

resource "azurerm_key_vault" "this" {
  #checkov:skip=CKV_AZURE_109:Public network access is needed by GitHub-hosted runners; access is RBAC-only
  #checkov:skip=CKV_AZURE_189:Same as above
  name                          = var.name
  resource_group_name           = var.resource_group_name
  location                      = var.location
  tenant_id                     = data.azurerm_client_config.current.tenant_id
  sku_name                      = "standard"
  rbac_authorization_enabled    = true
  purge_protection_enabled      = var.purge_protection_enabled
  soft_delete_retention_days    = var.soft_delete_retention_days
  public_network_access_enabled = true
  tags                          = var.tags

  network_acls {
    default_action = "Allow"
    bypass         = "AzureServices"
  }
}

resource "azurerm_role_assignment" "secrets_officers" {
  for_each             = var.secrets_officers
  scope                = azurerm_key_vault.this.id
  role_definition_name = "Key Vault Secrets Officer"
  principal_id         = each.value
}

resource "azurerm_role_assignment" "secrets_users" {
  for_each             = var.secrets_users
  scope                = azurerm_key_vault.this.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = each.value
}

# RBAC changes can take a minute to reach Key Vault's data plane.
resource "time_sleep" "rbac_propagation" {
  depends_on      = [azurerm_role_assignment.secrets_officers, azurerm_role_assignment.secrets_users]
  create_duration = "60s"
  triggers = {
    officers = join(",", sort(values(var.secrets_officers)))
    users    = join(",", sort(values(var.secrets_users)))
  }
}

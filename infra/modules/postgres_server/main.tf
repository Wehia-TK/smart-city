# One Burstable PostgreSQL Flexible Server shared by staging and production; each environment
# gets its own database and login, created by its own root (ADR 0006). The administrator
# password is generated here and only ever stored in Key Vault.

resource "random_password" "admin" {
  length      = 40
  special     = false # used in connection strings; length gives the strength
  min_upper   = 2
  min_lower   = 2
  min_numeric = 2
}

resource "azurerm_postgresql_flexible_server" "this" {
  #checkov:skip=CKV_AZURE_136:Geo-redundant backups are not worth the cost for this project
  name                          = var.name
  resource_group_name           = var.resource_group_name
  location                      = var.location
  version                       = var.postgres_version
  sku_name                      = var.sku_name
  storage_mb                    = var.storage_mb
  storage_tier                  = var.storage_tier
  auto_grow_enabled             = true
  backup_retention_days         = var.backup_retention_days
  geo_redundant_backup_enabled  = false
  public_network_access_enabled = true # firewall below; private networking would need a VNet and NAT
  administrator_login           = var.administrator_login
  administrator_password        = random_password.admin.result
  zone                          = var.zone
  tags                          = var.tags

  authentication {
    password_auth_enabled         = true
    active_directory_auth_enabled = false
  }

  # No prevent_destroy: environments are created for a test and destroyed right after
  # (docs/infra/terraform.md, "Test cycle"). Add it back if the platform is ever kept running.
  lifecycle {
    ignore_changes = [zone] # Azure may move the zone during maintenance
  }
}

resource "azurerm_postgresql_flexible_server_configuration" "require_tls" {
  name      = "require_secure_transport"
  server_id = azurerm_postgresql_flexible_server.this.id
  value     = "on"
}

resource "azurerm_postgresql_flexible_server_configuration" "log_connections" {
  name      = "log_connections"
  server_id = azurerm_postgresql_flexible_server.this.id
  value     = "on"
}

# "Allow public access from any Azure service": Container Apps on the consumption plan have no
# fixed outbound IPs. Connections still need a login, a password and TLS.
resource "azurerm_postgresql_flexible_server_firewall_rule" "azure_services" {
  name             = "allow-azure-services"
  server_id        = azurerm_postgresql_flexible_server.this.id
  start_ip_address = "0.0.0.0"
  end_ip_address   = "0.0.0.0"
}

resource "azurerm_postgresql_flexible_server_firewall_rule" "operators" {
  for_each         = var.operator_ip_addresses
  name             = "operator-${replace(each.value, ".", "-")}"
  server_id        = azurerm_postgresql_flexible_server.this.id
  start_ip_address = each.value
  end_ip_address   = each.value
}

resource "azurerm_key_vault_secret" "admin_password" {
  name            = "postgres-admin-password"
  value           = random_password.admin.result
  key_vault_id    = var.key_vault_id
  content_type    = "password"
  expiration_date = var.secret_expiration_date
}

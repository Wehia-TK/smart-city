output "id" {
  description = "Server resource ID."
  value       = azurerm_postgresql_flexible_server.this.id
}

output "fqdn" {
  description = "Host name clients connect to."
  value       = azurerm_postgresql_flexible_server.this.fqdn
}

output "administrator_login" {
  description = "Administrator user name."
  value       = azurerm_postgresql_flexible_server.this.administrator_login
}

output "admin_password_secret_name" {
  description = "Name of the Key Vault secret holding the administrator password."
  value       = azurerm_key_vault_secret.admin_password.name
}

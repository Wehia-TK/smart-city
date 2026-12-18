output "id" {
  description = "Registry resource ID."
  value       = azurerm_container_registry.this.id
}

output "login_server" {
  description = "Registry host name, for image references."
  value       = azurerm_container_registry.this.login_server
}

output "name" {
  description = "Registry name."
  value       = azurerm_container_registry.this.name
}

output "id" {
  description = "Container Apps environment resource ID."
  value       = azurerm_container_app_environment.this.id
}

output "default_domain" {
  description = "Default DNS suffix of apps in this environment."
  value       = azurerm_container_app_environment.this.default_domain
}

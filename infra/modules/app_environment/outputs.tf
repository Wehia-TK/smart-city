output "api_url" {
  description = "Public URL of the API."
  value       = "https://${azurerm_container_app.api.ingress[0].fqdn}"
}

output "web_url" {
  description = "Public URL of the web app."
  value       = local.web_origin
}

output "container_app_name" {
  description = "Container App name, used by the deploy pipeline."
  value       = azurerm_container_app.api.name
}

output "static_web_app_name" {
  description = "Static Web App name, used by the deploy pipeline."
  value       = azurerm_static_web_app.web.name
}

output "database_name" {
  description = "The environment's database."
  value       = postgresql_database.app.name
}

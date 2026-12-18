output "client_id" {
  description = "Application (client) ID; goes into the GitHub environment as AZURE_CLIENT_ID."
  value       = azuread_application.this.client_id
}

output "principal_id" {
  description = "Object ID of the service principal, for further role assignments."
  value       = azuread_service_principal.this.object_id
}

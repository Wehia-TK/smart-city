output "resource_group_name" {
  description = "The environment's resource group."
  value       = azurerm_resource_group.this.name
}

output "resource_group_id" {
  description = "The environment's resource group ID."
  value       = azurerm_resource_group.this.id
}

output "api_identity_id" {
  description = "Resource ID of the API's user-assigned identity."
  value       = azurerm_user_assigned_identity.api.id
}

output "api_identity_client_id" {
  description = "Client ID of the API's user-assigned identity."
  value       = azurerm_user_assigned_identity.api.client_id
}

output "key_vault_id" {
  description = "The environment's Key Vault."
  value       = module.key_vault.id
}

output "key_vault_name" {
  description = "The environment's Key Vault name."
  value       = module.key_vault.name
}

output "deploy_client_id" {
  description = "AZURE_CLIENT_ID for the GitHub environment."
  value       = module.deploy_identity.client_id
}

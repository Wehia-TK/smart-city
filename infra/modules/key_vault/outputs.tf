output "id" {
  description = "Vault resource ID; available only once the role assignments have propagated."
  value       = azurerm_key_vault.this.id
  depends_on  = [time_sleep.rbac_propagation]
}

output "name" {
  description = "Vault name."
  value       = azurerm_key_vault.this.name
}

output "vault_uri" {
  description = "Vault URI, for secret references."
  value       = azurerm_key_vault.this.vault_uri
}

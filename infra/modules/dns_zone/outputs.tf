output "name" {
  description = "Zone name."
  value       = azurerm_dns_zone.this.name
}

output "name_servers" {
  description = "Name servers to set at the domain registrar."
  value       = azurerm_dns_zone.this.name_servers
}

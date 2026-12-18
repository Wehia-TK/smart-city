output "id" {
  description = "IoT Hub resource ID."
  value       = azurerm_iothub.this.id
}

output "name" {
  description = "IoT Hub name."
  value       = azurerm_iothub.this.name
}

output "hostname" {
  description = "Host name devices connect to over MQTT."
  value       = azurerm_iothub.this.hostname
}

output "service_connection_string" {
  description = "Connection string with service rights only, for the API's direct method calls."
  value       = azurerm_iothub_shared_access_policy.service.primary_connection_string
  sensitive   = true
}

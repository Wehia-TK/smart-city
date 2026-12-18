output "workspace_id" {
  description = "Log Analytics workspace resource ID."
  value       = azurerm_log_analytics_workspace.this.id
}

output "application_insights_connection_string" {
  description = "Application Insights connection string for the API."
  value       = azurerm_application_insights.this.connection_string
  sensitive   = true
}

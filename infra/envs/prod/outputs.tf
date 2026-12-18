output "api_url" {
  description = "Public URL of the API."
  value       = module.app.api_url
}

output "web_url" {
  description = "Public URL of the web app."
  value       = module.app.web_url
}

output "container_app_name" {
  description = "Container App the pipeline deploys to."
  value       = module.app.container_app_name
}

output "static_web_app_name" {
  description = "Static Web App the pipeline deploys to."
  value       = module.app.static_web_app_name
}

output "resource_group_name" {
  description = "The environment's resource group."
  value       = local.foundation.resource_group_name
}

output "deploy_client_id" {
  description = "AZURE_CLIENT_ID for this GitHub environment."
  value       = local.foundation.deploy_client_id
}

# The environment roots read these through terraform_remote_state: treat them as an interface.

output "location" {
  description = "Azure region."
  value       = var.location
}

output "location_short" {
  description = "Short region code."
  value       = var.location_short
}

output "suffix" {
  description = "Random suffix used in globally unique names."
  value       = random_string.suffix.result
}

output "container_registry_login_server" {
  description = "Registry host name."
  value       = module.container_registry.login_server
}

output "container_registry_name" {
  description = "Registry name, for az acr commands."
  value       = module.container_registry.name
}

output "container_apps_environment_id" {
  description = "Shared Container Apps environment."
  value       = module.container_apps_env.id
}

output "postgres_fqdn" {
  description = "PostgreSQL host name."
  value       = module.postgres.fqdn
}

output "postgres_server_name" {
  description = "PostgreSQL server name, for firewall commands in the pipeline."
  value       = split("/", module.postgres.id)[8]
}

output "postgres_administrator_login" {
  description = "PostgreSQL administrator user."
  value       = module.postgres.administrator_login
}

output "platform_resource_group_name" {
  description = "Platform resource group."
  value       = azurerm_resource_group.platform.name
}

output "platform_key_vault_id" {
  description = "Platform Key Vault (PostgreSQL administrator password)."
  value       = module.key_vault.id
}

output "postgres_admin_password_secret_name" {
  description = "Secret holding the PostgreSQL administrator password."
  value       = module.postgres.admin_password_secret_name
}

output "iot_hub_hostname" {
  description = "IoT Hub host name for the devices."
  value       = module.iot_hub.hostname
}

output "environments" {
  description = "Per-environment foundation: resource group, Key Vault, identities."
  value = { for name, env in module.environment : name => {
    resource_group_name    = env.resource_group_name
    key_vault_id           = env.key_vault_id
    key_vault_name         = env.key_vault_name
    api_identity_id        = env.api_identity_id
    api_identity_client_id = env.api_identity_client_id
    deploy_client_id       = env.deploy_client_id
  } }
}

output "dns_name_servers" {
  description = "Name servers to set at the registrar, once a domain is configured."
  value       = var.domain_name == null ? [] : module.dns_zone[0].name_servers
}

output "iot_hub_service_connection_string" {
  description = "Service-only connection string the API uses for direct methods."
  value       = module.iot_hub.service_connection_string
  sensitive   = true
}

output "iot_events_topic_name" {
  description = "Event Grid system topic the environments subscribe to."
  value       = module.iot_hub.events_topic_name
}

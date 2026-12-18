variable "project" {
  description = "Short project code."
  type        = string
}

variable "environment" {
  description = "Environment name used in Azure resource names."
  type        = string

  validation {
    condition     = contains(["staging", "prod"], var.environment)
    error_message = "environment must be staging or prod."
  }
}

variable "github_environment" {
  description = "Matching GitHub environment name (case-sensitive): staging or Production."
  type        = string
}

variable "github_repository" {
  description = "owner/name of the GitHub repository."
  type        = string
}

variable "location" {
  description = "Azure region."
  type        = string
}

variable "location_short" {
  description = "Short region code used in names."
  type        = string
}

variable "suffix" {
  description = "Platform-wide random suffix for globally unique names."
  type        = string
}

variable "operator_object_id" {
  description = "Object ID of the person or group that operates the platform (gets secret access)."
  type        = string

  validation {
    condition     = can(regex("^[0-9a-f-]{36}$", var.operator_object_id))
    error_message = "operator_object_id must be an object ID (GUID)."
  }
}

variable "container_registry_id" {
  description = "Shared container registry."
  type        = string
}

variable "container_apps_environment_id" {
  description = "Shared Container Apps environment."
  type        = string
}

variable "postgres_server_id" {
  description = "Shared PostgreSQL server."
  type        = string
}

variable "platform_resource_group_id" {
  description = "Resource group of the shared platform."
  type        = string
}

variable "platform_key_vault_id" {
  description = "Platform Key Vault holding the PostgreSQL administrator password."
  type        = string
}

variable "iot_events_topic_id" {
  description = "Event Grid system topic of the IoT Hub; the deploy identity subscribes the API to it."
  type        = string
}

variable "state_container_id" {
  description = "Blob container holding the Terraform state files."
  type        = string

  validation {
    condition     = can(regex("(?i)/providers/Microsoft.Storage/storageAccounts/[^/]+/blobServices/default/containers/[^/]+$", var.state_container_id))
    error_message = "state_container_id must be a blob container resource ID."
  }
}

variable "extra_tags" {
  description = "Tags added to the standard set."
  type        = map(string)
  default     = {}
}

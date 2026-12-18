variable "project" {
  description = "Short project code used in every resource name."
  type        = string
  default     = "sc"
}

variable "location" {
  description = "Azure region for every resource (decision 2026-12-18: North Europe)."
  type        = string

  validation {
    condition     = contains(["northeurope", "westeurope", "uaenorth", "italynorth"], var.location)
    error_message = "location must be one of northeurope, westeurope, uaenorth, italynorth."
  }
}

variable "location_short" {
  description = "Short region code used in names."
  type        = string
}

variable "github_repository" {
  description = "owner/name of the GitHub repository whose environments may deploy."
  type        = string
}

variable "state_resource_group_name" {
  description = "Resource group of the Terraform state storage (from the bootstrap root)."
  type        = string
}

variable "state_storage_account_name" {
  description = "Terraform state storage account (from the bootstrap root)."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9]{3,24}$", var.state_storage_account_name))
    error_message = "state_storage_account_name must be 3-24 lowercase letters or digits."
  }
}

variable "state_container_name" {
  description = "Blob container holding the state files."
  type        = string
  default     = "tfstate"
}

variable "operator_object_id" {
  description = "Entra object ID of the operator (person or group). Defaults to whoever runs Terraform."
  type        = string
  default     = null

  validation {
    condition     = var.operator_object_id == null || can(regex("^[0-9a-f-]{36}$", var.operator_object_id))
    error_message = "operator_object_id must be an object ID (GUID) or null."
  }
}

variable "operator_ip_addresses" {
  description = "Operators' public IPv4 addresses allowed through the PostgreSQL firewall. Pass at run time (TF_VAR_operator_ip_addresses); never commit them."
  type        = set(string)
  default     = []
}

variable "postgres_version" {
  description = "Major PostgreSQL version."
  type        = string
  default     = "17"
}

variable "iot_hub_sku" {
  description = "F1 (free) or S1."
  type        = string
  default     = "F1"
}

variable "log_daily_quota_gb" {
  description = "Daily Log Analytics ingestion cap in GB."
  type        = number
  default     = 0.5
}

variable "monthly_budget" {
  description = "Monthly subscription budget that triggers emails to Owners."
  type        = number
  default     = 50
}

variable "domain_name" {
  description = "Custom domain for the apps, or null to use Azure's default host names."
  type        = string
  default     = null
}

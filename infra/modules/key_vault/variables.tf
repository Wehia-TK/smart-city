variable "name" {
  description = "Vault name: 3-24 letters, digits or hyphens, globally unique."
  type        = string

  validation {
    condition     = can(regex("^[a-zA-Z][a-zA-Z0-9-]{1,22}[a-zA-Z0-9]$", var.name)) && !strcontains(var.name, "--")
    error_message = "name must be 3-24 letters, digits or single hyphens, starting with a letter."
  }
}

variable "resource_group_name" {
  description = "Resource group to create the vault in."
  type        = string
}

variable "location" {
  description = "Azure region."
  type        = string
}

variable "purge_protection_enabled" {
  description = "Deleted secrets and the vault itself cannot be purged before the retention ends. Off by default so a destroy purges everything and the next apply starts clean."
  type        = bool
  default     = false
}

variable "soft_delete_retention_days" {
  description = "Days a deleted vault or secret can be recovered."
  type        = number
  default     = 7

  validation {
    condition     = var.soft_delete_retention_days >= 7 && var.soft_delete_retention_days <= 90
    error_message = "soft_delete_retention_days must be between 7 and 90."
  }
}

variable "secrets_officers" {
  description = "Principals that can read and write secrets, keyed by a stable label (for example operator, deploy-staging)."
  type        = map(string)
  default     = {}

  validation {
    condition     = alltrue([for id in values(var.secrets_officers) : can(regex("^[0-9a-f-]{36}$", id))])
    error_message = "secrets_officers values must be object IDs (GUIDs)."
  }
}

variable "secrets_users" {
  description = "Principals that can only read secrets (apps), keyed by a stable label."
  type        = map(string)
  default     = {}

  validation {
    condition     = alltrue([for id in values(var.secrets_users) : can(regex("^[0-9a-f-]{36}$", id))])
    error_message = "secrets_users values must be object IDs (GUIDs)."
  }
}

variable "tags" {
  description = "Tags for the vault."
  type        = map(string)
  default     = {}
}

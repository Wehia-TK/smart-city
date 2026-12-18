variable "name" {
  description = "Server name, globally unique (it becomes <name>.postgres.database.azure.com)."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$", var.name))
    error_message = "name must be 3-63 lowercase letters, digits or hyphens."
  }
}

variable "resource_group_name" {
  description = "Resource group to create the server in."
  type        = string
}

variable "location" {
  description = "Azure region."
  type        = string
}

variable "postgres_version" {
  description = "Major PostgreSQL version."
  type        = string
  default     = "17"

  validation {
    condition     = contains(["16", "17"], var.postgres_version)
    error_message = "postgres_version must be 16 or 17."
  }
}

variable "sku_name" {
  description = "Compute size. Only Burstable sizes are allowed, to keep costs predictable."
  type        = string
  default     = "B_Standard_B1ms"

  validation {
    condition     = contains(["B_Standard_B1ms", "B_Standard_B2s"], var.sku_name)
    error_message = "sku_name must be B_Standard_B1ms or B_Standard_B2s."
  }
}

variable "storage_mb" {
  description = "Storage size in MB."
  type        = number
  default     = 32768

  validation {
    condition     = contains([32768, 65536, 131072], var.storage_mb)
    error_message = "storage_mb must be 32768, 65536 or 131072."
  }
}

variable "storage_tier" {
  description = "Storage performance tier; P4 is the smallest, matching 32 GB."
  type        = string
  default     = "P4"

  validation {
    condition     = contains(["P4", "P6", "P10"], var.storage_tier)
    error_message = "storage_tier must be P4, P6 or P10."
  }
}

variable "backup_retention_days" {
  description = "Point-in-time restore window."
  type        = number
  default     = 7

  validation {
    condition     = var.backup_retention_days >= 7 && var.backup_retention_days <= 35
    error_message = "backup_retention_days must be between 7 and 35."
  }
}

variable "administrator_login" {
  description = "Administrator user name (not a reserved name such as admin, postgres or root)."
  type        = string
  default     = "scadmin"

  validation {
    condition     = can(regex("^[a-z][a-z0-9_]{2,62}$", var.administrator_login)) && !contains(["admin", "administrator", "postgres", "root", "azure_superuser", "guest", "public"], var.administrator_login)
    error_message = "administrator_login must be 3-63 lowercase letters, digits or underscores and not a reserved name."
  }
}

variable "zone" {
  description = "Availability zone, or null to let Azure choose."
  type        = string
  default     = null
}

variable "operator_ip_addresses" {
  description = "Public IPv4 addresses allowed to connect (operators running Terraform locally)."
  type        = set(string)
  default     = []

  validation {
    condition     = alltrue([for ip in var.operator_ip_addresses : can(cidrhost("${ip}/32", 0))])
    error_message = "operator_ip_addresses must contain plain IPv4 addresses."
  }
}

variable "key_vault_id" {
  description = "Key Vault that stores the administrator password."
  type        = string

  validation {
    condition     = can(regex("(?i)/providers/Microsoft.KeyVault/vaults/", var.key_vault_id))
    error_message = "key_vault_id must be a Key Vault resource ID."
  }
}

variable "secret_expiration_date" {
  description = "Expiry of the stored password secret (RFC 3339); a reminder to rotate it."
  type        = string
  default     = "2027-12-31T00:00:00Z"

  validation {
    condition     = can(formatdate("YYYY", var.secret_expiration_date))
    error_message = "secret_expiration_date must be an RFC 3339 timestamp."
  }
}

variable "tags" {
  description = "Tags for the server."
  type        = map(string)
  default     = {}
}

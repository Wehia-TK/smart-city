variable "name" {
  description = "Log Analytics workspace name."
  type        = string

  validation {
    condition     = can(regex("^[A-Za-z0-9][A-Za-z0-9-]{2,61}[A-Za-z0-9]$", var.name))
    error_message = "name must be 4-63 letters, digits or hyphens, starting and ending with a letter or digit."
  }
}

variable "application_insights_name" {
  description = "Application Insights resource name."
  type        = string
}

variable "resource_group_name" {
  description = "Resource group to create the resources in."
  type        = string
}

variable "location" {
  description = "Azure region."
  type        = string
}

variable "retention_in_days" {
  description = "Days to keep logs. 30 is included in the price; more costs extra."
  type        = number
  default     = 30

  validation {
    condition     = var.retention_in_days >= 30 && var.retention_in_days <= 730
    error_message = "retention_in_days must be between 30 and 730."
  }
}

variable "daily_quota_gb" {
  description = "Daily ingestion cap in GB; ingestion stops for the day when it is reached."
  type        = number
  default     = 0.5

  validation {
    condition     = var.daily_quota_gb >= 0.023 && var.daily_quota_gb <= 10
    error_message = "daily_quota_gb must be between 0.023 and 10 GB for this project."
  }
}

variable "tags" {
  description = "Tags for every resource."
  type        = map(string)
  default     = {}
}

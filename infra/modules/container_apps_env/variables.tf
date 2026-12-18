variable "name" {
  description = "Container Apps environment name."
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{0,58}[a-z0-9]$", var.name))
    error_message = "name must be 2-60 lowercase letters, digits or hyphens."
  }
}

variable "resource_group_name" {
  description = "Resource group to create the environment in."
  type        = string
}

variable "location" {
  description = "Azure region."
  type        = string
}

variable "log_analytics_workspace_id" {
  description = "Workspace that receives the apps' console and system logs."
  type        = string

  validation {
    condition     = can(regex("(?i)/providers/Microsoft.OperationalInsights/workspaces/", var.log_analytics_workspace_id))
    error_message = "log_analytics_workspace_id must be a Log Analytics workspace resource ID."
  }
}

variable "tags" {
  description = "Tags for the environment."
  type        = map(string)
  default     = {}
}

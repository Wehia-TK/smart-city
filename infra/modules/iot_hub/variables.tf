variable "name" {
  description = "IoT Hub name, globally unique."
  type        = string

  validation {
    condition     = can(regex("^[a-zA-Z0-9][a-zA-Z0-9-]{1,48}[a-zA-Z0-9]$", var.name))
    error_message = "name must be 3-50 letters, digits or hyphens."
  }
}

variable "resource_group_name" {
  description = "Resource group to create the hub in."
  type        = string
}

variable "location" {
  description = "Azure region."
  type        = string
}

variable "sku_name" {
  description = "F1 (free, 8,000 messages a day, one per subscription) or S1."
  type        = string
  default     = "F1"

  validation {
    condition     = contains(["F1", "S1"], var.sku_name)
    error_message = "sku_name must be F1 or S1 (Basic tiers cannot send commands to devices)."
  }
}

variable "tags" {
  description = "Tags for the hub."
  type        = map(string)
  default     = {}
}

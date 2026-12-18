variable "project" {
  description = "Short project code used in every resource name."
  type        = string
  default     = "sc"

  validation {
    condition     = can(regex("^[a-z][a-z0-9]{1,5}$", var.project))
    error_message = "project must be 2-6 lowercase letters or digits, starting with a letter."
  }
}

variable "location" {
  description = "Azure region for the state storage account."
  type        = string
  default     = "northeurope"

  validation {
    condition     = contains(["northeurope", "westeurope", "uaenorth", "italynorth"], var.location)
    error_message = "location must be one of northeurope, westeurope, uaenorth, italynorth."
  }
}

variable "location_short" {
  description = "Short region code used in names (for example neu for North Europe)."
  type        = string
  default     = "neu"

  validation {
    condition     = can(regex("^[a-z]{2,4}$", var.location_short))
    error_message = "location_short must be 2-4 lowercase letters."
  }
}

variable "enable_delete_lock" {
  description = "Put a CanNotDelete lock on the state storage account. Off for apply-test-destroy cycles."
  type        = bool
  default     = false
}

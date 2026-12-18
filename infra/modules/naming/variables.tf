variable "project" {
  description = "Short project code, 2-6 lowercase letters or digits."
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9]{1,5}$", var.project))
    error_message = "project must be 2-6 lowercase letters or digits, starting with a letter."
  }
}

variable "workload" {
  description = "What the names are for: platform (shared resources), staging or prod."
  type        = string

  validation {
    condition     = contains(["platform", "staging", "prod"], var.workload)
    error_message = "workload must be platform, staging or prod."
  }
}

variable "location_short" {
  description = "Short region code, for example neu for North Europe."
  type        = string

  validation {
    condition     = can(regex("^[a-z]{2,4}$", var.location_short))
    error_message = "location_short must be 2-4 lowercase letters."
  }
}

variable "suffix" {
  description = "Random suffix for globally unique names; empty for none."
  type        = string
  default     = ""

  validation {
    condition     = can(regex("^[a-z0-9]{0,6}$", var.suffix))
    error_message = "suffix must be up to 6 lowercase letters or digits."
  }
}

variable "extra_tags" {
  description = "Tags added to the standard set."
  type        = map(string)
  default     = {}
}

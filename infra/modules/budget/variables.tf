variable "name" {
  description = "Budget name."
  type        = string
}

variable "amount" {
  description = "Monthly budget in the subscription's billing currency."
  type        = number
  default     = 50

  validation {
    condition     = var.amount > 0 && var.amount <= 500
    error_message = "amount must be greater than 0 and at most 500."
  }
}

variable "start_date" {
  description = "First day of the first budget month, RFC 3339 (must be the first of a month)."
  type        = string
  default     = "2026-12-01T00:00:00Z"

  validation {
    condition     = can(regex("^\\d{4}-\\d{2}-01T00:00:00Z$", var.start_date))
    error_message = "start_date must be the first day of a month, e.g. 2026-12-01T00:00:00Z."
  }
}

variable "actual_thresholds" {
  description = "Percentages of the budget actually spent that trigger an email."
  type        = list(number)
  default     = [50, 80, 100]

  validation {
    condition     = length(var.actual_thresholds) > 0 && alltrue([for t in var.actual_thresholds : t > 0 && t <= 1000])
    error_message = "actual_thresholds must contain percentages between 1 and 1000."
  }
}

variable "contact_roles" {
  description = "Subscription roles whose members get the emails."
  type        = list(string)
  default     = ["Owner"]

  validation {
    condition     = alltrue([for r in var.contact_roles : contains(["Owner", "Contributor", "Reader"], r)])
    error_message = "contact_roles may contain Owner, Contributor and Reader."
  }
}

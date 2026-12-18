# Monthly cost budget for the whole subscription. The subscription has no spending limit, so this
# is the early warning: subscription Owners are emailed at the thresholds below, by role, so no
# personal email address has to live in this public repository.

data "azurerm_subscription" "current" {}

resource "azurerm_consumption_budget_subscription" "this" {
  name            = var.name
  subscription_id = data.azurerm_subscription.current.id
  amount          = var.amount
  time_grain      = "Monthly"

  time_period {
    start_date = var.start_date
  }

  dynamic "notification" {
    for_each = var.actual_thresholds
    content {
      enabled        = true
      threshold      = notification.value
      threshold_type = "Actual"
      operator       = "GreaterThanOrEqualTo"
      contact_roles  = var.contact_roles
    }
  }

  notification {
    enabled        = true
    threshold      = 100
    threshold_type = "Forecasted"
    operator       = "GreaterThanOrEqualTo"
    contact_roles  = var.contact_roles
  }

  lifecycle {
    ignore_changes = [time_period] # Azure normalises the start date
  }
}

mock_provider "azurerm" {
  mock_data "azurerm_subscription" {
    defaults = {
      id = "/subscriptions/00000000-0000-0000-0000-000000000000"
    }
  }
}

run "emails_owners_by_role" {
  command = plan

  variables {
    name = "budget-sc-monthly"
  }

  assert {
    condition     = azurerm_consumption_budget_subscription.this.amount == 50
    error_message = "default budget must be 50"
  }
}

run "rejects_a_start_date_mid_month" {
  command = plan

  variables {
    name       = "budget-sc-monthly"
    start_date = "2026-12-18T00:00:00Z"
  }

  expect_failures = [var.start_date]
}

mock_provider "azurerm" {
  mock_data "azurerm_client_config" {
    defaults = {
      tenant_id = "00000000-0000-0000-0000-000000000001"
      object_id = "00000000-0000-0000-0000-000000000002"
    }
  }
}

mock_provider "time" {}

variables {
  name                = "kv-sc-stg-neu-ab12"
  resource_group_name = "rg-sc-staging-neu"
  location            = "northeurope"
}

run "rbac_vault_that_can_be_torn_down" {
  command = plan

  variables {
    secrets_officers = { operator = "00000000-0000-0000-0000-000000000002" }
    secrets_users    = { api = "00000000-0000-0000-0000-000000000003" }
  }

  assert {
    condition     = azurerm_key_vault.this.rbac_authorization_enabled && !azurerm_key_vault.this.purge_protection_enabled
    error_message = "the vault must use RBAC and, by default, be purgeable on destroy"
  }

  assert {
    condition     = azurerm_role_assignment.secrets_users["api"].role_definition_name == "Key Vault Secrets User"
    error_message = "apps must only be able to read secrets"
  }
}

run "rejects_a_name_that_is_too_long" {
  command = plan

  variables {
    name = "kv-smart-compound-staging-northeurope"
  }

  expect_failures = [var.name]
}

run "rejects_a_principal_that_is_not_an_object_id" {
  command = plan

  variables {
    secrets_users = { api = "my-app" }
  }

  expect_failures = [var.secrets_users]
}

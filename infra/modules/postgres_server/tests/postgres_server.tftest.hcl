mock_provider "azurerm" {}
mock_provider "random" {}

variables {
  name                = "psql-sc-platform-neu-ab12"
  resource_group_name = "rg-sc-platform-neu"
  location            = "northeurope"
  key_vault_id        = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.KeyVault/vaults/kv-sc-plat-neu-ab12"
}

run "burstable_server_with_tls_and_no_geo_backup" {
  command = plan

  variables {
    operator_ip_addresses = ["203.0.113.7"]
  }

  assert {
    condition     = azurerm_postgresql_flexible_server.this.sku_name == "B_Standard_B1ms" && !azurerm_postgresql_flexible_server.this.geo_redundant_backup_enabled
    error_message = "the server must default to the cheapest Burstable size without geo-redundant backups"
  }

  assert {
    condition     = azurerm_postgresql_flexible_server_configuration.require_tls.value == "on"
    error_message = "TLS must be required"
  }

  assert {
    condition     = azurerm_postgresql_flexible_server_firewall_rule.operators["203.0.113.7"].start_ip_address == "203.0.113.7"
    error_message = "operator IPs must be allowed one by one"
  }
}

run "rejects_general_purpose_sizes" {
  command = plan

  variables {
    sku_name = "GP_Standard_D2s_v3"
  }

  expect_failures = [var.sku_name]
}

run "rejects_reserved_admin_names" {
  command = plan

  variables {
    administrator_login = "postgres"
  }

  expect_failures = [var.administrator_login]
}

run "rejects_cidr_ranges_for_operators" {
  command = plan

  variables {
    operator_ip_addresses = ["0.0.0.0/0"]
  }

  expect_failures = [var.operator_ip_addresses]
}

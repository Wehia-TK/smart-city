run "platform_names" {
  command = plan

  variables {
    project        = "sc"
    workload       = "platform"
    location_short = "neu"
    suffix         = "ab12"
  }

  assert {
    condition     = output.names.resource_group == "rg-sc-platform-neu"
    error_message = "unexpected resource group name"
  }

  assert {
    condition     = output.names.container_registry == "acrscplatformneuab12"
    error_message = "registry name must be alphanumeric with the suffix"
  }

  assert {
    condition     = length(output.names.key_vault) <= 24 && output.names.key_vault == "kv-sc-plat-neu-ab12"
    error_message = "Key Vault name must fit in 24 characters"
  }

  assert {
    condition     = output.tags["managed-by"] == "terraform" && output.tags.environment == "platform"
    error_message = "standard tags missing"
  }
}

run "environment_names" {
  command = plan

  variables {
    project        = "sc"
    workload       = "staging"
    location_short = "neu"
    suffix         = "ab12"
  }

  assert {
    condition     = output.names.container_app == "ca-sc-api-staging" && output.names.key_vault == "kv-sc-stg-neu-ab12"
    error_message = "unexpected environment names"
  }
}

run "rejects_unknown_workload" {
  command = plan

  variables {
    project        = "sc"
    workload       = "production"
    location_short = "neu"
  }

  expect_failures = [var.workload]
}

run "rejects_bad_project_code" {
  command = plan

  variables {
    project        = "Smart-Compound"
    workload       = "prod"
    location_short = "neu"
  }

  expect_failures = [var.project]
}

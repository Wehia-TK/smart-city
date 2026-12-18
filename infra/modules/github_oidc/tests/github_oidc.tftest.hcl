mock_provider "azurerm" {}
mock_provider "azuread" {}

variables {
  display_name       = "sp-sc-github-staging"
  github_repository  = "Wehia-TK/smart-city"
  github_environment = "staging"
}

run "trusts_only_the_named_environment" {
  command = plan

  assert {
    condition     = azuread_application_federated_identity_credential.environment.subject == "repo:Wehia-TK/smart-city:environment:staging"
    error_message = "the federated credential must be bound to one GitHub environment"
  }
}

run "refuses_roles_that_grant_access" {
  command = plan

  variables {
    role_assignments = { everything = { role = "Owner", scope = "/subscriptions/00000000-0000-0000-0000-000000000000" } }
  }

  expect_failures = [var.role_assignments]
}

run "refuses_unknown_github_environments" {
  command = plan

  variables {
    github_environment = "production"
  }

  expect_failures = [var.github_environment]
}

# An Entra ID application that GitHub Actions can sign in as without any stored secret
# (ADR 0009). Azure trusts GitHub's short-lived OIDC token only when its subject matches
# exactly, e.g. repo:Wehia-TK/smart-city:environment:staging, so a job outside that GitHub
# environment can never obtain this identity.

resource "azuread_application" "this" {
  display_name     = var.display_name
  sign_in_audience = "AzureADMyOrg"
  notes            = "GitHub Actions deploy identity for ${var.github_repository} (${var.github_environment}). Managed by Terraform."
}

resource "azuread_service_principal" "this" {
  client_id                    = azuread_application.this.client_id
  app_role_assignment_required = false
}

resource "azuread_application_federated_identity_credential" "environment" {
  application_id = azuread_application.this.id
  display_name   = "github-${lower(var.github_environment)}"
  description    = "GitHub Actions jobs in the ${var.github_environment} environment of ${var.github_repository}"
  audiences      = ["api://AzureADTokenExchange"]
  issuer         = "https://token.actions.githubusercontent.com"
  subject        = "repo:${var.github_repository}:environment:${var.github_environment}"
}

resource "azurerm_role_assignment" "this" {
  for_each             = var.role_assignments
  scope                = each.value.scope
  role_definition_name = each.value.role
  principal_id         = azuread_service_principal.this.object_id
  principal_type       = "ServicePrincipal"
}

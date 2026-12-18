# Remote state storage for every other Terraform root (ADR 0008). Applied once by hand with
# local state; its own state file stays on the operator's machine and is not needed again
# unless this storage account itself has to change.

data "azurerm_client_config" "current" {}

# Deterministic, globally unique name: derived from the subscription, so every root's
# backend.hcl can name the account without looking it up, and the subscription ID itself never
# appears in the repository.
locals {
  state_account_name = "st${var.project}tfstate${substr(sha1(data.azurerm_client_config.current.subscription_id), 0, 8)}"
}

resource "azurerm_resource_group" "state" {
  name     = "rg-${var.project}-tfstate-${var.location_short}"
  location = var.location
  tags     = local.tags
}

resource "azurerm_storage_account" "state" {
  #checkov:skip=CKV2_AZURE_1:Microsoft-managed keys are enough for Terraform state of a student project
  name                              = local.state_account_name
  resource_group_name               = azurerm_resource_group.state.name
  location                          = azurerm_resource_group.state.location
  account_tier                      = "Standard"
  account_replication_type          = "LRS"
  account_kind                      = "StorageV2"
  min_tls_version                   = "TLS1_2"
  https_traffic_only_enabled        = true
  allow_nested_items_to_be_public   = false
  shared_access_key_enabled         = false # Entra ID only: no account keys to leak
  default_to_oauth_authentication   = true
  infrastructure_encryption_enabled = true # double encryption at rest, no cost
  tags                              = local.tags

  blob_properties {
    versioning_enabled = true

    delete_retention_policy {
      days = 30
    }

    container_delete_retention_policy {
      days = 30
    }
  }
}

resource "azurerm_storage_container" "state" {
  name                  = "tfstate"
  storage_account_id    = azurerm_storage_account.state.id
  container_access_type = "private"
}

# The operator who runs Terraform locally reads and writes state through Entra ID.
resource "azurerm_role_assignment" "operator_state" {
  scope                = azurerm_storage_container.state.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = data.azurerm_client_config.current.object_id
}

# Off while the project runs as apply-test-destroy cycles (docs/infra/terraform.md); turn it on
# if the platform is ever left running, so the state cannot be deleted by accident.
resource "azurerm_management_lock" "state" {
  count      = var.enable_delete_lock ? 1 : 0
  name       = "do-not-delete-terraform-state"
  scope      = azurerm_storage_account.state.id
  lock_level = "CanNotDelete"
  notes      = "Holds the Terraform state for every Smart Compound environment."
}

locals {
  tags = {
    project     = var.project
    environment = "shared"
    managed-by  = "terraform"
    component   = "terraform-state"
  }
}

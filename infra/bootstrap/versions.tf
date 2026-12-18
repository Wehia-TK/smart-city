terraform {
  required_version = ">= 1.9.0, < 2.0.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 5.16"
    }
  }
}

# Subscription comes from the Azure CLI login (or ARM_SUBSCRIPTION_ID in CI), never from code.
provider "azurerm" {
  features {}
  storage_use_azuread             = true
  resource_provider_registrations = "core"
}

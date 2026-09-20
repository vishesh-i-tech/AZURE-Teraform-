terraform {
  required_version = ">= 1.5.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = ">= 4.2.0"
    }
  }
}

provider "azurerm" {
  subscription_id = local.subscription_id
  features {}
}

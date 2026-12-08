terraform {
  required_version = ">= 1.5.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = ">= 4.2.0"
    }
  }

  backend "azurerm" {
    resource_group_name  = "rg-iac-kv-dev-01"
    storage_account_name = "savishuterraformstate01"
    container_name       = "terraform-state"
    key                  = "dev.terraform.tfstate"
    use_azuread_auth     = true
  }
}

provider "azurerm" {
  subscription_id = local.subscription_id
  features {}
}

variable "subscription_id" {
  description = "Azure subscription ID used by the Azurerm provider."
  type        = string
  default     = null
}

variable "vm_admin_password" {
  description = "Administrator password for the sample Windows VM."
  type        = string
  default     = null
  sensitive   = true
}

variable "key_vault_name" {
  description = "Optional Azure Key Vault name override for secret retrieval."
  type        = string
  default     = null
}

variable "key_vault_resource_group_name" {
  description = "Optional Azure Key Vault resource group name override."
  type        = string
  default     = null
}

variable "vm_admin_password_secret_name" {
  description = "Optional Azure Key Vault secret name for the Windows VM administrator password."
  type        = string
  default     = null
}

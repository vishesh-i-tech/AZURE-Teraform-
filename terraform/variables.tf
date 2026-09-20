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

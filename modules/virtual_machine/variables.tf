variable "name" {
  description = "Virtual machine name."
  type        = string
}

variable "computer_name" {
  description = "Windows computer name (1-15 characters). Defaults to a 15-character prefix of var.name if null."
  type        = string
  default     = null

  validation {
    condition     = var.computer_name == null || (length(trimspace(var.computer_name)) >= 1 && length(trimspace(var.computer_name)) <= 15)
    error_message = "computer_name must be between 1 and 15 characters for Windows virtual machines."
  }
}

variable "resource_group_name" {
  description = "Resource group that contains the virtual machine."
  type        = string
}

variable "location" {
  description = "Azure region for the virtual machine."
  type        = string
}

variable "size" {
  description = "Azure VM size."
  type        = string
  default     = "Standard_B2s"
}

variable "admin_username" {
  description = "Administrator username for the Windows virtual machine."
  type        = string
}

variable "admin_password" {
  description = "Administrator password used for Windows VM access."
  type        = string
  sensitive   = true

  validation {
    condition     = var.admin_password != null && length(trimspace(var.admin_password)) > 0
    error_message = "admin_password must be provided via Azure Key Vault or var.vm_admin_password when a virtual machine is enabled."
  }
}

variable "subnet_id" {
  description = "Subnet ID used by the virtual machine NIC."
  type        = string
}

variable "public_ip_enabled" {
  description = "Whether to create a public IP for the virtual machine."
  type        = bool
  default     = true
}

variable "os_disk_type" {
  description = "Managed disk SKU for the OS disk."
  type        = string
  default     = "Standard_LRS"
}

variable "tags" {
  description = "Tags applied to the VM resources."
  type        = map(string)
  default     = {}
}

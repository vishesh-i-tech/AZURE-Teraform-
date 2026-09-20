variable "name" {
  description = "Virtual machine name."
  type        = string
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

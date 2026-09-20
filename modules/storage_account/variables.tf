variable "name" {
  description = "Storage account name. Must be globally unique."
  type        = string
}

variable "resource_group_name" {
  description = "Resource group that contains the storage account."
  type        = string
}

variable "location" {
  description = "Azure region for the storage account."
  type        = string
}

variable "account_tier" {
  description = "Storage account tier."
  type        = string
  default     = "Standard"
}

variable "account_replication_type" {
  description = "Storage account replication type."
  type        = string
  default     = "LRS"
}

variable "public_network_access_enabled" {
  description = "Whether public network access is enabled for the storage account."
  type        = bool
  default     = false
}

variable "tags" {
  description = "Tags applied to the storage account."
  type        = map(string)
  default     = {}
}

variable "shared_access_key_enabled" {
  description = "Whether shared access key is enabled for the storage account."
  type        = bool
  default     = false
}

variable "containers" {
  description = "Blob containers to create within the Storage Account."

  type = map(object({
    name                  = string
    container_access_type = optional(string, "private")
  }))

  default = {}
}

variable "file_shares" {
  description = "Azure File Shares to create within the Storage Account."

  type = map(object({
    name  = string
    quota = number
  }))

  default = {}
}
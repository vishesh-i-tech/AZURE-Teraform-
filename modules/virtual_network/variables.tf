variable "name" {
  description = "Virtual network name."
  type        = string
}

variable "resource_group_name" {
  description = "Resource group that contains the virtual network."
  type        = string
}

variable "location" {
  description = "Azure region for the virtual network."
  type        = string
}

variable "address_space" {
  description = "Address space assigned to the virtual network."
  type        = list(string)
}

variable "dns_servers" {
  description = "Optional DNS servers for the virtual network."
  type        = list(string)
  default     = []
}

variable "subnets" {
  description = "Subnets created in the virtual network."
  type        = map(any)
  default     = {}
}

variable "tags" {
  description = "Tags applied to the virtual network."
  type        = map(string)
  default     = {}
}

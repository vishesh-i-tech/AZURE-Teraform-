resource "azurerm_storage_account" "this" {
  name                     = var.name
  resource_group_name      = var.resource_group_name
  location                 = var.location
  account_tier             = var.account_tier
  account_replication_type = var.account_replication_type

  public_network_access = var.public_network_access_enabled ? "Enabled" : "Disabled"
  min_tls_version       = "TLS1_2"

  allow_nested_items_to_be_public = false

  shared_access_key_enabled = var.shared_access_key_enabled

  tags = var.tags
}


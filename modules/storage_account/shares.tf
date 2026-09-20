resource "azurerm_storage_share" "this" {
  for_each = var.file_shares

  name               = each.value.name
  storage_account_id = azurerm_storage_account.this.id

  quota = each.value.quota
}
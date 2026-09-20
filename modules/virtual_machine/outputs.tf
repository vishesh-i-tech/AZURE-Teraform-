output "id" {
  value = azurerm_windows_virtual_machine.this.id
}

output "name" {
  value = azurerm_windows_virtual_machine.this.name
}

output "public_ip_address" {
  value = var.public_ip_enabled ? azurerm_public_ip.this[0].ip_address : null
}

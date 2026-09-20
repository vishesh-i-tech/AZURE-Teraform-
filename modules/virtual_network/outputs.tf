output "id" {
  value = azurerm_virtual_network.this.id
}

output "name" {
  value = azurerm_virtual_network.this.name
}

output "subnets" {
  value = {
    for key, subnet in azurerm_subnet.this : key => {
      id   = subnet.id
      name = subnet.name
    }
  }
}
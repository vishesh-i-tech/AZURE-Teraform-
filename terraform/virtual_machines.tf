locals {
  vm_admin_password = coalesce(var.vm_admin_password, try(local.settings.vm_admin_password, null))
}

module "virtual_machines" {
  source = "../modules/virtual_machine"

  for_each = {
    for key, value in try(local.settings.virtual_machines, {}) : key => value
    if try(value.enabled, false)
  }

  name                = try(each.value.name, each.key)
  resource_group_name = local.resource_groups[each.value.resource_group_key].name
  location            = try(each.value.location, local.settings.location)
  size                = try(each.value.size, "Standard_B2s")
  admin_username      = try(each.value.admin_username, "azureuser")
  admin_password      = try(each.value.admin_password, local.vm_admin_password)
  subnet_id           = local.subnets["${each.value.vnet_key}-${each.value.subnet_key}"].id
  public_ip_enabled   = try(each.value.public_ip_enabled, true)
  os_disk_type        = try(each.value.os_disk_type, "Standard_LRS")
  tags                = merge(try(local.settings.tags, {}), try(each.value.tags, {}))
}

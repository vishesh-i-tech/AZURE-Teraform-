locals {
  enabled_virtual_machines = {
    for key, value in try(local.settings.virtual_machines, {}) : key => value
    if try(value.enabled, false)
  }

  key_vault_name = try(
    coalesce(
      try(length(trimspace(var.key_vault_name)) > 0 ? var.key_vault_name : null, null),
      try(length(trimspace(local.settings.key_vault.name)) > 0 ? local.settings.key_vault.name : null, null)
    ),
    null
  )

  key_vault_resource_group_name = try(
    coalesce(
      try(length(trimspace(var.key_vault_resource_group_name)) > 0 ? var.key_vault_resource_group_name : null, null),
      try(length(trimspace(local.settings.key_vault.resource_group_name)) > 0 ? local.settings.key_vault.resource_group_name : null, null)
    ),
    null
  )

  vm_admin_password_secret_name = try(
    coalesce(
      try(length(trimspace(var.vm_admin_password_secret_name)) > 0 ? var.vm_admin_password_secret_name : null, null),
      try(length(trimspace(local.settings.key_vault.vm_admin_password_secret_name)) > 0 ? local.settings.key_vault.vm_admin_password_secret_name : null, null)
    ),
    "vm-admin-password"
  )

  key_vault_enabled = (
    try(local.settings.key_vault.enabled, false) &&
    local.key_vault_name != null &&
    local.key_vault_resource_group_name != null
  )

  vm_admin_password = try(
    coalesce(
      local.effective_vm_admin_password,
      try(data.azurerm_key_vault_secret.vm_admin_password[0].value, null)
    ),
    null
  )
}

data "azurerm_key_vault" "this" {
  count = length(local.enabled_virtual_machines) > 0 && local.key_vault_enabled ? 1 : 0

  name                = local.key_vault_name
  resource_group_name = local.key_vault_resource_group_name
}

data "azurerm_key_vault_secret" "vm_admin_password" {
  count = length(local.enabled_virtual_machines) > 0 && local.key_vault_enabled ? 1 : 0

  name         = local.vm_admin_password_secret_name
  key_vault_id = data.azurerm_key_vault.this[0].id
}

module "virtual_machines" {
  source = "../modules/virtual_machine"

  for_each = local.enabled_virtual_machines

  name                = try(each.value.name, each.key)
  computer_name       = try(each.value.computer_name, null)
  resource_group_name = local.resource_groups[each.value.resource_group_key].name
  location            = try(each.value.location, local.settings.location)
  size                = try(each.value.size, "Standard_B2s")
  admin_username      = try(each.value.admin_username, "azureuser")
  admin_password      = try(length(trimspace(each.value.admin_password)) > 0 ? each.value.admin_password : local.vm_admin_password, local.vm_admin_password)
  subnet_id           = local.subnets["${each.value.vnet_key}-${each.value.subnet_key}"].id
  public_ip_enabled   = try(each.value.public_ip_enabled, true)
  os_disk_type        = try(each.value.os_disk_type, "Standard_LRS")
  tags                = merge(try(local.settings.tags, {}), try(each.value.tags, {}))
}

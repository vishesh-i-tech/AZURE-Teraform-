locals {
  storage_accounts = {
    for key, module_instance in module.storage_accounts : key => module_instance
  }
}

module "storage_accounts" {
  source = "../modules/storage_account"

  for_each = {
    for key, value in try(local.settings.storage_accounts, {}) : key => value
    if try(value.enabled, false)
  }

  name = each.value.name

  resource_group_name = local.resource_groups[each.value.resource_group_key].name

  location = try(
    each.value.location,
    local.settings.location
  )

  account_tier = try(
    each.value.account_tier,
    "Standard"
  )

  account_replication_type = try(
    each.value.account_replication_type,
    "LRS"
  )

  public_network_access_enabled = try(
    each.value.public_network_access_enabled,
    false
  )

  # Blob containers
  containers = try(
    each.value.containers,
    {}
  )

  # Azure File Shares
  file_shares = try(
    each.value.file_shares,
    {}
  )

  tags = merge(
    try(local.settings.tags, {}),
    try(each.value.tags, {})
  )
}
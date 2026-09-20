locals {
  virtual_networks = {
    for key, m in module.virtual_networks : key => m
  }

  subnets = try(merge([
    for vnet_key, m in module.virtual_networks : {
      for subnet_key, subnet in m.subnets : "${vnet_key}-${subnet_key}" => subnet
    }
  ]...), {})
}

module "virtual_networks" {
  source = "../modules/virtual_network"

  for_each = {
    for key, value in try(local.settings.virtual_networks, {}) : key => value
    if try(value.enabled, false)
  }

  name                = try(each.value.name, each.key)
  resource_group_name = local.resource_groups[each.value.resource_group_key].name
  location            = try(each.value.location, local.settings.location)
  address_space       = try(each.value.address_space, [])
  dns_servers         = try(each.value.dns_servers, [])
  subnets             = try(each.value.subnets, {})
  tags                = merge(try(local.settings.tags, {}), try(each.value.tags, {}))
}

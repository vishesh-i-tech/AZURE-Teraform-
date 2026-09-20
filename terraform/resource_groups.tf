locals {
  resource_groups = {
    for key, m in module.resource_groups : key => m
  }
}

module "resource_groups" {
  source = "../modules/resource_group"

  for_each = {
    for key, value in try(local.settings.resource_groups, {}) : key => value
    if try(value.enabled, false)
  }

  name     = try(each.value.name, each.key)
  location = try(each.value.location, local.settings.location)
  tags     = merge(try(local.settings.tags, {}), try(each.value.tags, {}))
}

output "resource_groups" {
  value = {
    for key, module_instance in module.resource_groups : key => module_instance.name
  }
}

output "virtual_networks" {
  value = {
    for key, module_instance in module.virtual_networks : key => module_instance.name
  }
}

output "storage_accounts" {
  value = {
    for key, module_instance in module.storage_accounts : key => module_instance.name
  }
}

output "virtual_machine_public_ips" {
  value = {
    for key, module_instance in module.virtual_machines : key => module_instance.public_ip_address
  }
}

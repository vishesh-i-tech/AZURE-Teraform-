locals {
  #env_dir = "../environment/${terraform.workspace}"
  env_dir = "../environment/dev"
  settings_pattern_files = try(sort(fileset(local.env_dir, "settings*.yaml")), [])
  settings_files         = [for file_name in local.settings_pattern_files : "${local.env_dir}/${file_name}"]

  settings = merge([for path in local.settings_files : try(yamldecode(file(path)), {})]...)

  subscription_id = try(var.subscription_id, local.settings.subscription_id, null)

  effective_vm_admin_password = coalesce(
    try(length(trimspace(var.vm_admin_password)) > 0 ? var.vm_admin_password : null, null),
    try(local.settings.vm_admin_password, null)
  )
}

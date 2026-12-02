locals {
  #env_dir = "../environment/${terraform.workspace}"
  env_dir                = "../environment/dev"
  settings_pattern_files = try(sort(fileset(local.env_dir, "settings*.yaml")), [])
  settings_files         = [for file_name in local.settings_pattern_files : "${local.env_dir}/${file_name}"]

  settings = merge([for path in local.settings_files : try(yamldecode(file(path)), {})]...)

  subscription_id = try(
    coalesce(
      try(length(trimspace(var.subscription_id)) > 0 ? var.subscription_id : null, null),
      try(length(trimspace(local.settings.subscription_id)) > 0 ? local.settings.subscription_id : null, null)
    ),
    null
  )

  effective_vm_admin_password = try(
    coalesce(
      try(length(trimspace(var.vm_admin_password)) > 0 ? var.vm_admin_password : null, null),
      try(length(trimspace(local.settings.vm_admin_password)) > 0 ? local.settings.vm_admin_password : null, null)
    ),
    null
  )
}

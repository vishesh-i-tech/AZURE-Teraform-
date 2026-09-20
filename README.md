# Sample Terraform Solution

This folder shows a minimal Azure Terraform layout based on the repository pattern:

- `environment/<workspace>` contains one or more `settings*.yaml` files.
- `terraform` merges those YAML files for the active Terraform workspace.
- `modules` contains simple local modules.

## Included resources

- Resource group
- Virtual network with one subnet
- Storage account
- Windows virtual machine with NIC and optional public IP

## Usage

From `sample/terraform`:

```powershell
terraform init
terraform workspace new dev
terraform workspace select dev
terraform plan -var "subscription_id=<subscription-guid>" -var "vm_admin_password=<strong-password>"
```

Notes:

- The storage account name in `environment/dev/settings_storage_accounts.yaml` must be globally unique.
- `subscription_id` and `vm_admin_password` can be set in `environment/<workspace>/settings*.yaml`.
- If `-var` is provided for `subscription_id` or `vm_admin_password`, that value takes precedence over the settings file value.
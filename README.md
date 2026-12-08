# Azure IaC: A YAML-Driven Modular Terraform Framework

This repository provides a reusable, configuration-driven Infrastructure-as-Code (IaC) foundation for Microsoft Azure using modular Terraform, YAML environment configuration, Azure Key Vault secret retrieval, and GitHub Actions CI/CD.

## Prerequisites

- **Terraform CLI**: `>= 1.5.0`
- **AzureRM Provider**: `>= 4.2.0` (locked in `terraform/.terraform.lock.hcl`)
- **Azure CLI (`az`)**: Signed in locally via `az login`
- **Azure Subscription**: Active Azure subscription
- **Azure Key Vault**: Prerequisite vault storing the Windows VM administrator password secret (never stored in YAML or Git)

## Folder Structure

```text
.
├── .github/workflows/
│   └── pipeline.yml                      # CI/CD pipeline (schema/policy check, fmt, validate, plan, apply, audit)
├── environment/
│   └── dev/
│       ├── settings_main.yaml            # Global location, tags, and Key Vault reference
│       ├── settings_resource_groups.yaml # Resource group definitions
│       ├── settings_vnet.yaml            # Virtual network and subnet definitions
│       ├── settings_storage_accounts.yaml# Storage account, container, and file share settings
│       └── settings_virtual_machines.yaml# Windows VM definitions (reference keys, no secrets)
├── modules/
│   ├── resource_group/                   # azurerm_resource_group
│   ├── virtual_network/                  # azurerm_virtual_network + azurerm_subnet
│   ├── storage_account/                  # azurerm_storage_account + containers + file shares
│   └── virtual_machine/                  # azurerm_public_ip + azurerm_network_interface + azurerm_windows_virtual_machine
├── scripts/
│   ├── validate_yaml.py                  # Pre-Terraform YAML schema and static security policy validator
│   └── post_deploy_audit.py              # Post-deployment Azure security check and audit report generator
└── terraform/
    ├── terraform.tf                      # Terraform & azurerm provider configuration
    ├── locals.tf                         # Loads and merges environment/dev/settings*.yaml via yamldecode()
    ├── variables.tf                      # Optional variable overrides (subscription_id, vm_admin_password, key_vault_*)
    ├── outputs.tf                        # Root outputs
    ├── resource_groups.tf                # Instantiates resource_group modules via for_each
    ├── virtual_networks.tf               # Instantiates virtual_network modules and maps subnet IDs
    ├── storage_accounts.tf               # Instantiates storage_account modules
    └── virtual_machines.tf               # Conditionally reads Key Vault secret & instantiates VM modules
```

## YAML Configuration Fields

All `environment/dev/settings*.yaml` files are merged by `terraform/locals.tf` using `yamldecode()`. Each resource block uses `enabled: true | false` so resources can be toggled without editing `.tf` code:

- `settings_main.yaml`: `location`, `tags`, and `key_vault` (`enabled`, `name`, `resource_group_name`, `vm_admin_password_secret_name`).
- `settings_resource_groups.yaml`: `resource_groups.<key>` with `enabled`, `name`, optional `location`/`tags`.
- `settings_vnet.yaml`: `virtual_networks.<key>` with `enabled`, `name`, `resource_group_key`, `address_space`, `dns_servers`, and `subnets.<subkey>` (`enabled`, `name`, `address_prefixes`).
- `settings_storage_accounts.yaml`: `storage_accounts.<key>` with `enabled`, globally unique `name`, `resource_group_key`, `account_tier`, `account_replication_type`, `public_network_access_enabled`, `containers`, and `file_shares`.
- `settings_virtual_machines.yaml`: `virtual_machines.<key>` with `enabled`, `name`, `computer_name` (1–15 characters), `resource_group_key`, `vnet_key`, `subnet_key`, `size`, `admin_username`, `public_ip_enabled`, and `os_disk_type`.

## Module Inputs and Outputs

| Module | Key Inputs | Outputs |
| --- | --- | --- |
| `resource_group` | `name`, `location`, `tags` | `id`, `name`, `location` |
| `virtual_network` | `name`, `resource_group_name`, `location`, `address_space`, `dns_servers`, `subnets`, `tags` | `id`, `name`, `subnets` |
| `storage_account` | `name`, `resource_group_name`, `location`, `account_tier`, `account_replication_type`, `public_network_access_enabled`, `shared_access_key_enabled`, `containers`, `file_shares`, `tags` | `id`, `name`, `primary_blob_endpoint` |
| `virtual_machine` | `name`, `computer_name`, `resource_group_name`, `location`, `size`, `admin_username`, `admin_password`, `subnet_id`, `public_ip_enabled`, `os_disk_type`, `tags` | `id`, `name`, `public_ip_address` |

Root `terraform/outputs.tf` exposes: `resource_groups`, `virtual_networks`, `storage_accounts`, and `virtual_machine_public_ips`.

## Azure Key Vault Prerequisite Setup

Store the Windows VM password in a dedicated resource group so `terraform destroy` on `dev` does not delete the Key Vault:

```powershell
az group create --name rg-iac-kv-dev-01 --location centralindia
az keyvault create --name <unique-kv-name> --resource-group rg-iac-kv-dev-01 --location centralindia --enable-rbac-authorization false
az keyvault secret set --vault-name <unique-kv-name> --name vm-admin-password --value '<StrongPassword>'
```

Then update the non-secret `key_vault` section in `environment/dev/settings_main.yaml` (`enabled: true`, `name`, `resource_group_name`). If all VMs have `enabled: false`, Terraform skips Key Vault lookup and requires no VM password.

## Local Run Commands

Run pre-Terraform YAML schema & policy validation from the repository root:

```powershell
python scripts/validate_yaml.py --env dev
```

Run Terraform commands from `terraform/`:

```powershell
terraform fmt -check -recursive ..
terraform init
terraform validate
terraform plan
terraform apply
```

Run post-deployment security verification & audit log generation from the repository root:

```powershell
python scripts/post_deploy_audit.py --env dev
```

To clean up deployed Azure resources:

```powershell
terraform destroy
```

*(Optionally, runtime overrides can be passed without writing secrets to files using `-var "subscription_id=<guid>"` or `-var "vm_admin_password=<password>"`.)*

## GitHub Actions CI/CD Setup

The workflow `.github/workflows/pipeline.yml` runs a hybrid pipeline:
1. **`ci_validate`** (`ubuntu-latest`): runs `python scripts/validate_yaml.py --env dev`, `terraform fmt -check -recursive`, `terraform init -backend=false`, and `terraform validate` with no Azure credentials required.
2. **`plan`** (`ubuntu-latest`): re-checks YAML policy, signs in to Azure through OIDC, runs `terraform init`, and executes `terraform plan` (retrieving `vm-admin-password` live from `kv-aziac-dev-vishesh01`).
3. **`apply`** (`ubuntu-latest`, `environment: dev`): signs in through OIDC, runs `terraform apply -auto-approve`, runs `python scripts/post_deploy_audit.py --env dev`, and uploads the audit report artifact. Enable **Required reviewers** in GitHub **Settings → Environments → `dev`** to enforce human approval before `apply`.

Setup steps for GitHub-hosted runners:
1. Create a Microsoft Entra application/service principal and configure an OIDC federated credential for this GitHub repository and the `dev` environment.
2. Give the identity the Azure permissions needed to create the configured resources, `get` access to the VM password secret in `kv-aziac-dev-vishesh01`, and **Storage Blob Data Contributor** access to `savishuterraformstate01`.
3. Add `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, and `AZURE_SUBSCRIPTION_ID` as GitHub Actions secrets or environment secrets.
4. *(Optional)* In **Settings → Environments → `dev`**, add Required Reviewers to pause before `apply`.

Terraform state is stored remotely in storage account `savishuterraformstate01`, container `terraform-state`, under the key `dev.terraform.tfstate`. The plan job creates the container if it does not already exist.

## Security Baseline and Current Limitations

- **Built-in storage security defaults**: `modules/storage_account/main.tf` enforces `min_tls_version = "TLS1_2"` and `allow_nested_items_to_be_public = false`; `settings_storage_accounts.yaml` sets `public_network_access_enabled: false` and the module defaults `shared_access_key_enabled = false`.
- **Single environment & sensitive remote state**: Only the `dev` environment is configured (`locals.tf` uses `../environment/dev`). Terraform state is stored in `savishuterraformstate01`; restrict access because retrieved secrets can appear in state. Keep `*.tfstate*` excluded from Git.
- **Windows VM only**: `modules/virtual_machine` provisions Windows Server 2022 Datacenter Azure Edition (`computer_name` must be 1–15 characters).
- **Globally unique storage name**: `name` in `environment/dev/settings_storage_accounts.yaml` must be globally unique across Azure.

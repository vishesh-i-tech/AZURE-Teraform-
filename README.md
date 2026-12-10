# Azure IaC: A YAML-Driven Modular Terraform Framework

This repository provides a reusable, configuration-driven Infrastructure-as-Code (IaC) foundation for Microsoft Azure using modular Terraform, YAML environment configuration, Azure Key Vault secret retrieval, pre/post-deployment Python policy checks, and a GitHub Actions OIDC CI/CD pipeline.

## Prerequisites

- **Terraform CLI**: `>= 1.5.0` (CI pipeline pins `1.16.2`)
- **AzureRM Provider**: `>= 4.2.0` (locked at `5.5.0` in `terraform/.terraform.lock.hcl`)
- **Python**: `>= 3.12` with `pyyaml` (for `scripts/validate_yaml.py`; `scripts/post_deploy_audit.py` uses Python stdlib)
- **Azure CLI (`az`)**: Signed in locally via `az login` for local Terraform runs and live audits
- **Azure Subscription**: Active Azure subscription
- **Azure Key Vault & Remote State Storage**: Prerequisite vault (`kv-aziac-dev-vishesh01`) storing the Windows VM administrator password secret, and remote state storage account (`savishuterraformstate01`) in dedicated resource group `rg-iac-kv-dev-01`

## Folder Structure

```text
.
├── .github/workflows/
│   └── pipeline.yml                       # CI/CD pipeline (validate, OIDC plan, apply + audit, destroy)
├── docs/
│   ├── github-oidc-azure-setup.md         # Microsoft Entra ID OIDC setup guide for GitHub Actions
│   └── screenshots/                       # Redacted CI/CD and Azure Portal verification screenshots
├── environment/
│   └── dev/
│       ├── settings_main.yaml             # Global location, tags, and Key Vault reference
│       ├── settings_resource_groups.yaml  # Resource group definitions
│       ├── settings_vnet.yaml             # Virtual network and subnet definitions
│       ├── settings_storage_accounts.yaml # Storage account, container, and file share settings
│       └── settings_virtual_machines.yaml # Windows VM definitions (reference keys, no secrets)
├── figures/                               # Architecture diagrams and experimental evaluation logs
├── modules/
│   ├── resource_group/                    # azurerm_resource_group
│   ├── virtual_network/                   # azurerm_virtual_network + azurerm_subnet
│   ├── storage_account/                   # azurerm_storage_account + containers + file shares
│   └── virtual_machine/                   # azurerm_public_ip + azurerm_network_interface + azurerm_windows_virtual_machine
├── scripts/
│   ├── validate_yaml.py                   # Pre-Terraform YAML schema and static security policy validator
│   └── post_deploy_audit.py               # Post-deployment Azure security check and audit report generator
└── terraform/
    ├── .terraform.lock.hcl                # Provider lockfile (hashicorp/azurerm 5.5.0)
    ├── terraform.tf                       # Terraform, azurerm provider, and azurerm remote backend config
    ├── locals.tf                          # Loads and merges environment/dev/settings*.yaml via yamldecode()
    ├── variables.tf                       # Optional variable overrides (subscription_id, vm_admin_password, key_vault_*)
    ├── outputs.tf                         # Root outputs
    ├── resource_groups.tf                 # Instantiates resource_group modules via for_each
    ├── virtual_networks.tf                # Instantiates virtual_network modules and maps subnet IDs
    ├── storage_accounts.tf                # Instantiates storage_account modules
    └── virtual_machines.tf                # Conditionally reads Key Vault secret & instantiates VM modules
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

Store the Windows VM password in a dedicated resource group so `terraform destroy` on `dev` does not delete the Key Vault or remote Terraform state:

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

For offline formatting and syntax checks (without connecting to the AzureRM remote backend), run from `terraform/`:

```powershell
terraform fmt -check -recursive ..
terraform init -backend=false -input=false
terraform validate
```

To plan, apply, and verify against Azure (requires `az login` with **Storage Blob Data Contributor** on `savishuterraformstate01` and Key Vault access):

```powershell
terraform init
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

The workflow `.github/workflows/pipeline.yml` triggers on `push` to `main`, `pull_request` to `main`, and manual `workflow_dispatch` (`action: plan | apply`, `destroy: true | false`), and runs up to four jobs on `ubuntu-latest`:

1. **`ci_validate`** (`Schema, Policy, and Syntax Validate`): runs `python scripts/validate_yaml.py --env dev`, `terraform fmt -check -recursive`, `terraform init -backend=false -input=false`, and `terraform validate` with no Azure credentials required.
2. **`plan`** (`Terraform Plan (Key Vault + Azure)`, skipped when `destroy == true`): re-checks YAML policy, signs in to Azure via OIDC (`azure/login@v3`), ensures the `terraform-state` container exists in `savishuterraformstate01`, runs `terraform init`, and executes `terraform plan` (retrieving `vm-admin-password` live from `kv-aziac-dev-vishesh01`).
3. **`apply`** (`Deploy to Azure (dev)`, `environment: dev`, runs on `push` to `main` or `workflow_dispatch` with `action=apply` and `destroy=false`): signs in via OIDC, runs `terraform apply -auto-approve`, runs `python scripts/post_deploy_audit.py --env dev` (writing the audit summary to the GitHub Actions Job Summary), and uploads `reports/` as the `deployment-audit-report` artifact (30-day retention).
4. **`destroy`** (`Destroy Azure Infrastructure (dev)`, `environment: dev`, runs only on `workflow_dispatch` on `main` with `destroy=true`): signs in via OIDC, previews `terraform plan -destroy`, and executes `terraform destroy -auto-approve`.

Setup steps for GitHub-hosted runners (see [docs/github-oidc-azure-setup.md](docs/github-oidc-azure-setup.md) for full CLI commands and repository-ID qualified OIDC subjects):
1. Create a Microsoft Entra application/service principal and configure OIDC federated credentials for `main`, `pull_request`, and the `dev` environment.
2. Grant the service principal permissions to deploy resources (`Contributor`), read secrets from `kv-aziac-dev-vishesh01` (`get`/`list` or `Key Vault Secrets User`), and **Storage Blob Data Contributor** on `savishuterraformstate01`.
3. Add `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, and `AZURE_SUBSCRIPTION_ID` as GitHub Actions repository secrets (no `AZURE_CLIENT_SECRET` required).
4. *(Optional)* In **Settings → Environments → `dev`**, add Required Reviewers to enforce manual approval before `apply` or `destroy`.

Terraform state is stored remotely in storage account `savishuterraformstate01`, container `terraform-state`, under the key `dev.terraform.tfstate` using Azure AD authentication (`use_azuread_auth = true`).

## Deployment & Verification Screenshots

*(Personal usernames, account details, and profile avatars have been blurred in the screenshots below.)*

### 1. CI/CD Push Pipeline (`pipeline.yml`)
Automated `push` run completing `Schema, Policy, and Syntax Validate` (16s), OIDC `Terraform Plan` (40s), and `Deploy to Azure (dev)` (43s), while cleanly skipping `Destroy`.

![GitHub Actions Push Pipeline](docs/screenshots/01_cicd_push_pipeline.png)

### 2. Manual Infrastructure Teardown (`workflow_dispatch` Destroy)
Manual `workflow_dispatch` run with `destroy: true`, executing `Schema, Policy, and Syntax Validate` (13s) directly into `Destroy Azure Infrastructure (dev)` (2m 41s) while skipping `Plan` and `Deploy`.

![GitHub Actions Destroy Workflow](docs/screenshots/02_cicd_destroy_pipeline.png)

### 3. GitHub Actions Workflow Runs History
Recent successful `pipeline.yml` executions on `main`, including commit `316ba0a` (`Working Code`) and subsequent manual dispatch run `#6`.

![GitHub Actions Workflow Runs](docs/screenshots/03_cicd_workflow_runs.png)

### 4. Post-Deployment Security Audit Report
Automated `scripts/post_deploy_audit.py` summary rendered in GitHub Actions reporting `Overall Status: PASS` *(captured during CI run `#2` prior to renaming `terraform.yml` to `pipeline.yml`)*.

![Post-Deployment Security Audit Report](docs/screenshots/04_post_deploy_audit_report.png)

### 5. Provisioned Azure Resources (`rg-sample-dev-ae-01`)
Azure Portal overview showing all deployed resources in Central India (`stsampledevae01`, `vm-sample-dev-ae-01`, NIC, Public IP, OS Disk, and `vnet-sample-dev-ae-01`).

![Azure Portal Resource Group Overview](docs/screenshots/05_azure_portal_resources.png)

## Security Baseline and Current Limitations

- **Built-in storage security defaults**: `modules/storage_account/main.tf` enforces `min_tls_version = "TLS1_2"` and `allow_nested_items_to_be_public = false`; `settings_storage_accounts.yaml` sets `public_network_access_enabled: false` (mapped to `public_network_access = "Enabled" | "Disabled"` for AzureRM `5.5.0`) and the module defaults `shared_access_key_enabled = false`.
- **Single environment & sensitive remote state**: Only the `dev` environment is configured (`locals.tf` uses `../environment/dev`). Terraform state is stored in `savishuterraformstate01`; restrict access because retrieved secrets can appear in state. Keep `*.tfstate*` excluded from Git.
- **Windows VM only**: `modules/virtual_machine` provisions Windows Server 2022 Datacenter Azure Edition (`computer_name` must be 1–15 characters).
- **Globally unique storage name**: `name` in `environment/dev/settings_storage_accounts.yaml` must be globally unique across Azure.

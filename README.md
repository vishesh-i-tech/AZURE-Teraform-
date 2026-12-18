# Azure IaC: A YAML-Driven Modular Terraform Framework

This repository provides a reusable, configuration-driven Infrastructure-as-Code (IaC) foundation for Microsoft Azure using modular Terraform, YAML environment configuration, Azure Key Vault secret retrieval, pre/post-deployment Python policy checks, and a GitHub Actions OIDC CI/CD pipeline.

## Prerequisites

- **Terraform CLI**: `>= 1.5.0` (CI pipeline pins `1.16.2`)
- **AzureRM Provider**: `>= 4.2.0` (locked at `5.5.0` in `terraform/.terraform.lock.hcl`)
- **Python**: `>= 3.12` with `pyyaml` (for `scripts/validate_yaml.py`; `scripts/post_deploy_audit.py` uses Python stdlib)
- **Azure CLI (`az`)**: Signed in locally via `az login` for local Terraform runs and live audits
- **Azure Subscription**: Active Azure subscription
- **Azure Key Vault**: Pre-created vault holding the Windows VM admin password (referenced in `environment/dev/settings_main.yaml`)
- **Remote State Storage**: Azure Storage Account `savishuterraformstate01` (container `terraform-state`, key `dev.terraform.tfstate`, Azure AD auth)

## Repository Structure

```text
.
├── .github/workflows/pipeline.yml        # GitHub Actions OIDC CI/CD workflow
├── environment/dev/                      # Declarative YAML settings (no secrets)
│   ├── settings_main.yaml
│   ├── settings_resource_groups.yaml
│   ├── settings_vnet.yaml
│   ├── settings_storage_accounts.yaml
│   └── settings_virtual_machines.yaml
├── modules/                              # Reusable Terraform modules
│   ├── resource_group/
│   ├── virtual_network/
│   ├── storage_account/
│   └── virtual_machine/
├── scripts/
│   ├── validate_yaml.py                  # Pre-Terraform schema & security policy gate
│   └── post_deploy_audit.py              # Post-apply live Azure security audit
├── terraform/                            # Root composition, remote backend & outputs
│   ├── terraform.tf
│   ├── locals.tf
│   ├── variables.tf
│   ├── resource_groups.tf
│   ├── virtual_networks.tf
│   ├── storage_accounts.tf
│   ├── virtual_machines.tf
│   └── outputs.tf
├── architecture diagram.png
├── Azure_IaC_0_to_End_Run_Guide.png
├── Azure_IaC_Presentation_and_Study_Guide.pdf
└── zDOCUMENTS/
    ├── exhibition/                       # Final exhibition deliverables
    │   ├── POSTER.pdf
    │   ├── Poster.docx
    │   ├── Presentation.pdf
    │   ├── Synopsis.pdf
    │   ├── Report.pdf
    │   ├── Report.docx
    │   ├── Patent.pdf
    │   └── architecture diagram.pdf
    ├── Presentation.pptx                 # Editable widescreen slide deck
    ├── Research paper - Revised.pdf
    ├── Research paper - Revised.docx
    ├── Azure IaC PPT.pdf
    ├── UML Diagrams/                     # UML/DFD diagrams & paper figures
    ├── Screenshots of Project/           # Redacted CI/CD, validation & Azure screenshots
    └── logo's/
```

## YAML Configuration (`environment/dev/`)

All `environment/dev/settings*.yaml` files are merged by `terraform/locals.tf` using `yamldecode()`. Each resource block uses `enabled: true | false` so resources can be toggled without editing `.tf` code:

- `settings_main.yaml`: `location`, `tags`, and `key_vault` (`enabled`, `name`, `resource_group_name`, `vm_admin_password_secret_name`).
- `settings_resource_groups.yaml`: `resource_groups.<key>` with `enabled`, `name`, optional `location`/`tags` (currently `rg-sample-dev-ae-01: enabled: true`, `rg-sample-dev-ae-02: enabled: false`).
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
3. **`apply`** (`Deploy to Azure (dev)`, `environment: dev`, runs only on manual `workflow_dispatch` on `main` with `action=apply` and `destroy=false`): signs in via OIDC, runs `terraform apply -auto-approve`, runs `python scripts/post_deploy_audit.py --env dev` (writing the audit summary to the GitHub Actions Job Summary), and uploads `reports/` as the `deployment-audit-report` artifact (30-day retention).
4. **`destroy`** (`Destroy Azure Infrastructure (dev)`, `environment: dev`, runs only on manual `workflow_dispatch` on `main` with `destroy=true`): signs in via OIDC, previews `terraform plan -destroy`, and executes `terraform destroy -auto-approve`.

Setup steps for GitHub-hosted runners:
1. Create a Microsoft Entra application/service principal and configure OIDC federated credentials for `main`, `pull_request`, and the `dev` environment.
2. Grant the service principal permissions to deploy resources (`Contributor`), read secrets from `kv-aziac-dev-vishesh01` (`get`/`list` or `Key Vault Secrets User`), and **Storage Blob Data Contributor** on `savishuterraformstate01`.
3. Add `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, and `AZURE_SUBSCRIPTION_ID` as GitHub Actions repository secrets (no `AZURE_CLIENT_SECRET` required).
4. *(Optional)* In **Settings → Environments → `dev`**, add Required Reviewers to enforce manual approval before `apply` or `destroy`.

Terraform state is stored remotely in storage account `savishuterraformstate01`, container `terraform-state`, under the key `dev.terraform.tfstate` using Azure AD authentication (`use_azuread_auth = true`).

## Deployment & Verification Screenshots

*(Personal usernames, account details, and profile avatars have been blurred in the screenshots below.)*

### 1. CI/CD Push Pipeline (`pipeline.yml`)
Automated `push` run completing `Schema, Policy, and Syntax Validate` (16s), OIDC `Terraform Plan` (40s), and `Deploy to Azure (dev)` (43s), while cleanly skipping `Destroy`.

![GitHub Actions Push Pipeline](zDOCUMENTS/Screenshots%20of%20Project/01_cicd_push_pipeline.png)

### 2. Manual Infrastructure Teardown (`workflow_dispatch` Destroy)
Manual `workflow_dispatch` run with `destroy: true`, executing `Schema, Policy, and Syntax Validate` (13s) directly into `Destroy Azure Infrastructure (dev)` (2m 41s) while skipping `Plan` and `Deploy`.

![GitHub Actions Destroy Workflow](zDOCUMENTS/Screenshots%20of%20Project/02_cicd_destroy_pipeline.png)

### 3. GitHub Actions Workflow Runs History
Recent successful `pipeline.yml` executions on `main`, including commit `316ba0a` (`Working Code`) and subsequent manual dispatch run `#6`.

![GitHub Actions Workflow Runs](zDOCUMENTS/Screenshots%20of%20Project/03_cicd_workflow_runs.png)

### 4. Post-Deployment Security Audit Report
Automated `scripts/post_deploy_audit.py` summary rendered in GitHub Actions reporting `Overall Status: PASS` *(captured during CI run `#2` prior to renaming `terraform.yml` to `pipeline.yml`)*.

![Post-Deployment Security Audit Report](zDOCUMENTS/Screenshots%20of%20Project/04_post_deploy_audit_report.png)

### 5. Provisioned Azure Resources (`rg-sample-dev-ae-01`)
Azure Portal overview showing all deployed resources in Central India (`stsampledevae01`, `vm-sample-dev-ae-01`, NIC, Public IP, OS Disk, and `vnet-sample-dev-ae-01`).

![Azure Portal Resource Group Overview](zDOCUMENTS/Screenshots%20of%20Project/05_azure_portal_resources.png)

## Security Baseline and Current Limitations

- **Built-in storage security defaults**: `modules/storage_account/main.tf` enforces `min_tls_version = "TLS1_2"` and `allow_nested_items_to_be_public = false`; `settings_storage_accounts.yaml` sets `public_network_access_enabled: false` (mapped to `public_network_access = "Enabled" | "Disabled"` for AzureRM `5.5.0`) and the module defaults `shared_access_key_enabled = false`.
- **Single environment & sensitive remote state**: Only the `dev` environment is configured (`locals.tf` uses `../environment/dev`). Terraform state is stored in `savishuterraformstate01`; restrict access because retrieved secrets can appear in state. Keep `*.tfstate*` excluded from Git.
- **Windows VM only**: `modules/virtual_machine` provisions Windows Server 2022 Datacenter Azure Edition (`computer_name` must be 1–15 characters).
- **Globally unique storage name**: `name` in `environment/dev/settings_storage_accounts.yaml` must be globally unique across Azure.

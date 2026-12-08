# GitHub Actions OIDC Authentication for Azure

This guide configures the identity used by `.github/workflows/pipeline.yml`. The
pipeline uses GitHub's OpenID Connect (OIDC) token to authenticate to Azure
without storing a client secret.

## Prerequisites

- Azure CLI installed locally
- Permission to create Microsoft Entra applications and service principals
- Permission to create Azure role assignments
- Access to GitHub repository settings

## 1. Sign in to Azure

```bash
az login
az account set --subscription "<subscription-id>"
az account show
```

Record the subscription and tenant IDs:

```bash
az account show \
  --query "{tenantId:tenantId, subscriptionId:id}" \
  --output json
```

## 2. Create the Microsoft Entra application

```bash
appId=$(az ad app create \
  --display-name "github-azure-terraform-deploy" \
  --query appId \
  --output tsv)
echo "$appId"
```

Verify that `appId` contains a value, then save it as the GitHub secret named:

```text
AZURE_CLIENT_ID
```

Create the associated service principal:

```bash
az ad sp create --id "<AZURE_CLIENT_ID>"
```

## 3. Create GitHub federated credentials

The repository workflow runs plans for pushes and pull requests and deploys
through the `dev` GitHub environment. Create credentials for each relevant
subject.

### Pushes to `main`

GitHub's exact OIDC subject is sometimes repository-ID qualified. Use the
`subject` shown in the failed `azure/login` output. For this repository, the
observed subject is:

```text
repo:vishesh-i-tech@241993820/AZURE-Teraform-@1378207199:ref:refs/heads/main
```

```bash
az ad app federated-credential create \
  --id "$appId" \
  --parameters '{
    "name": "github-main",
    "issuer": "https://token.actions.githubusercontent.com",
    "subject": "repo:vishesh-i-tech@241993820/AZURE-Teraform-@1378207199:ref:refs/heads/main",
    "audiences": ["api://AzureADTokenExchange"]
  }'
```

### Pull requests

```bash
az ad app federated-credential create \
  --id "$appId" \
  --parameters '{
    "name": "github-pull-request",
    "issuer": "https://token.actions.githubusercontent.com",
    "subject": "repo:vishesh-i-tech/AZURE-Teraform-:pull_request",
    "audiences": ["api://AzureADTokenExchange"]
  }'
```

### `dev` deployment environment

```bash
az ad app federated-credential create \
  --id "$appId" \
  --parameters '{
    "name": "github-dev-environment-id-qualified",
    "issuer": "https://token.actions.githubusercontent.com",
    "subject": "repo:vishesh-i-tech@241993820/AZURE-Teraform-@1378207199:environment:dev",
    "audiences": ["api://AzureADTokenExchange"]
  }'
```

Do not create an `AZURE_CLIENT_SECRET`; OIDC authentication does not require it.

## 4. Grant Azure permissions

Grant the identity permission to deploy the Terraform resources:

```bash
az role assignment create \
  --assignee "<AZURE_CLIENT_ID>" \
  --role "Contributor" \
  --scope "/subscriptions/<subscription-id>"
```

Grant access to the Terraform state blob:

```bash
az role assignment create \
  --assignee "<AZURE_CLIENT_ID>" \
  --role "Storage Blob Data Contributor" \
  --scope "/subscriptions/<subscription-id>/resourceGroups/rg-iac-kv-dev-01/providers/Microsoft.Storage/storageAccounts/savishuterraformstate01"
```

If the VM password is in a Key Vault configured with access policies, grant
secret access:

```bash
az keyvault set-policy \
  --name "kv-aziac-dev-vishesh01" \
  --spn "<AZURE_CLIENT_ID>" \
  --secret-permissions get list
```

For a Key Vault configured with Azure RBAC, use:

```bash
az role assignment create \
  --assignee "<AZURE_CLIENT_ID>" \
  --role "Key Vault Secrets User" \
  --scope "/subscriptions/<subscription-id>/resourceGroups/rg-iac-kv-dev-01/providers/Microsoft.KeyVault/vaults/kv-aziac-dev-vishesh01"
```

## 5. Add GitHub Actions secrets

Open:

```text
Repository
→ Settings
→ Secrets and variables
→ Actions
→ New repository secret
```

Create these repository secrets:

| Secret | Value |
| --- | --- |
| `AZURE_CLIENT_ID` | Microsoft Entra application/client ID |
| `AZURE_TENANT_ID` | Microsoft Entra tenant/directory ID |
| `AZURE_SUBSCRIPTION_ID` | Azure subscription ID |

Repository-level secrets are used because both the `plan` and `apply` jobs
authenticate, while only `apply` currently declares the `dev` environment.

## 6. Verify the setup

Confirm the federated credentials:

```bash
az ad app federated-credential list \
  --id "<AZURE_CLIENT_ID>" \
  --output table
```

Confirm Azure role assignments:

```bash
az role assignment list \
  --assignee "<AZURE_CLIENT_ID>" \
  --all \
  --output table
```

Run the workflow manually from the GitHub Actions page. The `Login to Azure`
step should succeed and the `Verify Azure CLI Session` step should show the
expected subscription.

If Azure reports `No matching federated identity record found`, copy the exact
value after `presented assertion subject` from the GitHub Actions error. The
federated credential's subject must match that complete value character for
character. Its issuer must be:

```text
https://token.actions.githubusercontent.com
```

Its audience must be:

```text
api://AzureADTokenExchange
```

## Authentication flow

```text
GitHub Actions runner
    ↓ requests OIDC token
GitHub issues a short-lived identity token
    ↓ exchanges token with Microsoft Entra ID
Microsoft Entra validates the federated credential
    ↓ issues a short-lived Azure access token
azure/login configures Azure CLI
    ↓
Terraform and Azure CLI access Azure
```

The identities and scope should be restricted to the minimum permissions
required by this project. Review role assignments and federated credential
subjects whenever the repository, branch, or GitHub environment changes.

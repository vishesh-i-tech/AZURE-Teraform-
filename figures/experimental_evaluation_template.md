# Experimental Evaluation Log & Data Collection Template

This log records all **verified observed deployments** alongside blank template rows for controlled **Manual Azure Portal** trials (corresponding to Paper Section 7, Table 1, Fig. 4, and Fig. 5).

## 1. Deployment Time Comparison Log (Fig. 4)

| Approach | Trial | Date (IST) | Schema / Validate (s) | Plan (s) | Apply / Audit (s) | Total (s) | Resources | Outcome |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Terraform Local CLI | T1 | 2026-12-02 | — *(incl. in Plan)* | 9.24 | 114.37 | **123.60** | 9 | Success |
| GitHub Actions CI/CD (Part A, `6d3cc9a`) | CI1 | 2026-12-02 | 10.00 | 47.00 | 139.00 | **196.00** *(active jobs)* | 9 | Success |
| GitHub Actions CI/CD (Full, `db00513`) | CI2 | 2026-12-02 | 14.00 | 53.00 | 144.00 | **211.00** *(221 s total)* | 9 | Success (6/6 audit) |
| Manual Azure Portal | M1 | 2026-12-07 | N/A | N/A | 742.00 | **742.00** *(12m 22s)* | 9 | Success *(clean re-run)* |
| Manual Azure Portal | M2 | 2026-12-07 | N/A | N/A | 618.00 | **618.00** *(10m 18s)* | 9 | Success |
| Manual Azure Portal | M3 | 2026-12-07 | N/A | N/A | 564.00 | **564.00** *(9m 24s)* | 9 | Success |

> **Manual Trial Summary:** Mean active creation time across `M1`–`M3` = **641.3 s (~10.7 min)** (range **564–742 s**), excluding **~8–15 min** of inter-trial Resource Group deletions (two **4–7 min** waits while Azure deleted VM, NIC, and storage between runs). Compared to the Manual Portal mean (`641.3 s`), **Terraform CLI (`123.60 s`) is ~5.2× faster** and **GitHub CI/CD #2 (`221 s`) is ~2.9× faster**.

## 2. Deployment Success Rate Log (Fig. 5)

$$\text{Success Rate (\%)} = \frac{\text{Successful Deployments}}{\text{Total Deployment Attempts}} \times 100$$

| Category | Successful | Total Attempts | Success Rate (%) | Notes |
| --- | ---: | ---: | ---: | --- |
| Terraform IaC (Post-Validation Apply) | 3 | 3 | **100.0%** | Local CLI T1 + CI1 + CI2 (0 Azure apply failures) |
| Terraform IaC (All Attempts Incl. Pre-Check) | 3 | 4 | **75.0%** | 1 pre-apply catch on initial Key Vault password complexity |
| Manual Azure Portal | 3 | 4 | **75.0%** | 1 failed attempt during M1: missed disabling `allowSharedKeyAccess` and `publicNetworkAccess` on Storage Account `stsampledevae01` (left at Azure Portal defaults), failing the post-deploy security audit; deleted Resource Group and re-ran M1–M3 cleanly (3/4 attempts succeeded). |

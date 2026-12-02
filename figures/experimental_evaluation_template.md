# Experimental Evaluation Log & Data Collection Template

This log records all **verified observed deployments** alongside blank template rows for controlled **Manual Azure Portal** trials (corresponding to Paper Section 7, Table 1, Fig. 4, and Fig. 5).

## 1. Deployment Time Comparison Log (Fig. 4)

| Approach | Trial | Date (IST) | Schema / Validate (s) | Plan (s) | Apply / Audit (s) | Total (s) | Resources | Outcome |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Terraform Local CLI | T1 | 2026-12-02 | — *(incl. in Plan)* | 9.24 | 114.37 | **123.60** | 9 | Success |
| GitHub Actions CI/CD (Part A, `6d3cc9a`) | CI1 | 2026-12-02 | 10.00 | 47.00 | 139.00 | **196.00** *(active jobs)* | 9 | Success |
| GitHub Actions CI/CD (Full, `db00513`) | CI2 | 2026-12-02 | 14.00 | 53.00 | 144.00 | **211.00** *(221 s total)* | 9 | Success (6/6 audit) |
| Manual Azure Portal | M1 | *To be measured* | N/A | N/A | *To be measured* | *To be measured* | 9 | *Pending* |
| Manual Azure Portal | M2 | *To be measured* | N/A | N/A | *To be measured* | *To be measured* | 9 | *Pending* |
| Manual Azure Portal | M3 | *To be measured* | N/A | N/A | *To be measured* | *To be measured* | 9 | *Pending* |

## 2. Deployment Success Rate Log (Fig. 5)

$$\text{Success Rate (\%)} = \frac{\text{Successful Deployments}}{\text{Total Deployment Attempts}} \times 100$$

| Category | Successful | Total Attempts | Success Rate (%) | Notes |
| --- | ---: | ---: | ---: | --- |
| Terraform IaC (Post-Validation Apply) | 3 | 3 | **100.0%** | Local CLI T1 + CI1 + CI2 (0 Azure apply failures) |
| Terraform IaC (All Attempts Incl. Pre-Check) | 3 | 4 | **75.0%** | 1 pre-apply catch on initial Key Vault password complexity |
| Manual Azure Portal | *TBD* | *TBD* | *To be measured* | Record total click-through attempts, misconfigurations, and retries |

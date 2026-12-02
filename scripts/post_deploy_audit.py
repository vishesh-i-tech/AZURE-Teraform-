#!/usr/bin/env python3
"""Post-deployment security verification and audit report generator.

Implements Layer 5 (Verification and Reporting Layer) of the Azure IaC framework:
- Collects deployment metadata (timestamp, Git commit SHA, actor, Terraform outputs).
- Verifies live Azure security baseline properties via Azure CLI when resources exist.
- Writes structured JSON and Markdown audit reports without exposing secrets.
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def run_command(args: list[str], cwd: Path) -> tuple[int, str, str]:
    """Execute a subprocess command safely without a shell."""
    proc = subprocess.run(
        args,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def get_git_metadata(repo_root: Path) -> dict[str, str]:
    """Retrieve current commit SHA and branch name."""
    sha = os.environ.get("GITHUB_SHA", "")[:7]
    branch = os.environ.get("GITHUB_REF_NAME", "")

    if not sha:
        rc, out, _ = run_command(["git", "rev-parse", "--short", "HEAD"], repo_root)
        sha = out if rc == 0 and out else "unknown"
    if not branch:
        rc, out, _ = run_command(["git", "rev-parse", "--abbrev-ref", "HEAD"], repo_root)
        branch = out if rc == 0 and out else "unknown"

    actor = os.environ.get("GITHUB_ACTOR") or getpass.getuser()
    return {"commit_sha": sha, "branch": branch, "actor": actor}


def get_terraform_outputs(tf_dir: Path) -> dict[str, Any]:
    """Read Terraform root outputs via `terraform output -json`."""
    if not shutil.which("terraform"):
        return {}
    rc, out, _ = run_command(["terraform", "output", "-json"], tf_dir)
    if rc != 0 or not out:
        return {}
    try:
        parsed = json.loads(out)
    except json.JSONDecodeError:
        return {}
    return {
        key: val.get("value") if isinstance(val, dict) else val
        for key, val in parsed.items()
    }


def resolve_az_executable() -> str | None:
    """Locate Azure CLI executable across Windows and Linux."""
    return shutil.which("az") or shutil.which("az.cmd")


def verify_azure_resources(
    outputs: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Run live Azure CLI security and provisioning checks on deployed resources."""
    az_bin = resolve_az_executable()
    if az_bin is None:
        return [
            {
                "check": "azure_cli_available",
                "target": "environment",
                "status": "FAIL",
                "detail": "Azure CLI executable not found on PATH.",
            }
        ], []

    rg_map = outputs.get("resource_groups") or {}
    sa_map = outputs.get("storage_accounts") or {}
    rg_names = list(rg_map.values()) if isinstance(rg_map, dict) else []
    sa_names = list(sa_map.values()) if isinstance(sa_map, dict) else []

    checks: list[dict[str, Any]] = []
    live_inventory: list[dict[str, Any]] = []

    for rg_name in rg_names:
        rc, out, err = run_command(
            [
                az_bin,
                "resource",
                "list",
                "--resource-group",
                str(rg_name),
                "--query",
                "[].{name:name, type:type, location:location, provisioningState:provisioningState}",
                "-o",
                "json",
            ],
            Path.cwd(),
        )
        if rc != 0:
            checks.append(
                {
                    "check": "resource_group_inventory",
                    "target": str(rg_name),
                    "status": "FAIL",
                    "detail": err or "Failed to query resources in resource group.",
                }
            )
            continue

        resources = json.loads(out) if out else []
        live_inventory.extend(resources)
        checks.append(
            {
                "check": "resource_group_inventory",
                "target": str(rg_name),
                "status": "PASS" if resources else "WARN",
                "detail": f"Observed {len(resources)} resource(s) in {rg_name}.",
            }
        )

    for sa_name in sa_names:
        matching_rg = rg_names[0] if len(rg_names) == 1 else ""
        for item in live_inventory:
            if item.get("name") == sa_name:
                break
        if not matching_rg:
            rc_list, out_list, _ = run_command(
                [
                    az_bin,
                    "storage",
                    "account",
                    "list",
                    "--query",
                    f"[?name=='{sa_name}'].resourceGroup | [0]",
                    "-o",
                    "tsv",
                ],
                Path.cwd(),
            )
            if rc_list == 0 and out_list:
                matching_rg = out_list.strip()

        if not matching_rg:
            checks.append(
                {
                    "check": "storage_account_lookup",
                    "target": str(sa_name),
                    "status": "FAIL",
                    "detail": "Could not determine resource group for storage account.",
                }
            )
            continue

        rc, out, err = run_command(
            [
                az_bin,
                "storage",
                "account",
                "show",
                "--name",
                str(sa_name),
                "--resource-group",
                str(matching_rg),
                "-o",
                "json",
            ],
            Path.cwd(),
        )
        if rc != 0 or not out:
            checks.append(
                {
                    "check": "storage_account_show",
                    "target": str(sa_name),
                    "status": "FAIL",
                    "detail": err or "Failed to inspect storage account.",
                }
            )
            continue

        sa_data = json.loads(out)
        expectations = [
            ("storage_min_tls_1_2", sa_data.get("minimumTlsVersion") == "TLS1_2", sa_data.get("minimumTlsVersion")),
            ("storage_no_public_blob", sa_data.get("allowBlobPublicAccess") is False, sa_data.get("allowBlobPublicAccess")),
            ("storage_public_network_disabled", sa_data.get("publicNetworkAccess") == "Disabled", sa_data.get("publicNetworkAccess")),
            ("storage_shared_key_disabled", sa_data.get("allowSharedKeyAccess") is False, sa_data.get("allowSharedKeyAccess")),
            ("storage_provisioning_succeeded", sa_data.get("provisioningState") == "Succeeded", sa_data.get("provisioningState")),
        ]
        for check_name, passed, observed in expectations:
            checks.append(
                {
                    "check": check_name,
                    "target": str(sa_name),
                    "status": "PASS" if passed else "FAIL",
                    "detail": f"Observed={observed}",
                }
            )

    return checks, live_inventory


def build_markdown_report(report: dict[str, Any]) -> str:
    """Format audit report dictionary as Markdown."""
    lines = [
        "# Azure IaC Post-Deployment Audit Report",
        "",
        f"- **Timestamp (UTC)**: `{report['timestamp_utc']}`",
        f"- **Environment**: `{report['environment']}`",
        f"- **Git Commit**: `{report['git']['commit_sha']}` (`{report['git']['branch']}`)",
        f"- **Executed By**: `{report['git']['actor']}`",
        f"- **Overall Status**: **{report['overall_status']}**",
        "",
        "## Terraform Outputs",
        "",
        "```json",
        json.dumps(report["terraform_outputs"], indent=2),
        "```",
        "",
        "## Security & Provisioning Checks",
        "",
        "| Check | Target | Status | Detail |",
        "| --- | --- | --- | --- |",
    ]
    if report["checks"]:
        for item in report["checks"]:
            lines.append(
                f"| `{item['check']}` | `{item['target']}` | **{item['status']}** | {item['detail']} |"
            )
    else:
        lines.append("| `none` | `-` | **SKIPPED** | No deployed resources found or Azure check skipped. |")

    return "\n".join(lines) + "\n"


def main() -> int:
    """Run post-deployment verification checks and persist audit reports."""
    parser = argparse.ArgumentParser(
        description="Verify deployed Azure IaC security settings and write an audit report."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Repository root directory.",
    )
    parser.add_argument(
        "--env",
        default="dev",
        help="Environment label recorded in the audit report.",
    )
    parser.add_argument(
        "--report-dir",
        type=Path,
        default=None,
        help="Directory for generated audit reports (default: <repo-root>/reports).",
    )
    parser.add_argument(
        "--skip-azure",
        action="store_true",
        help="Skip live Azure CLI queries and record local Terraform outputs only.",
    )
    args = parser.parse_args()

    repo_root = args.repo_root.resolve()
    tf_dir = repo_root / "terraform"
    report_dir = (args.report_dir or (repo_root / "reports")).resolve()
    report_dir.mkdir(parents=True, exist_ok=True)

    now = datetime.now(timezone.utc)
    git_meta = get_git_metadata(repo_root)
    outputs = get_terraform_outputs(tf_dir)

    has_deployed = any(
        isinstance(v, dict) and len(v) > 0 for v in outputs.values()
    )

    if args.skip_azure or not has_deployed:
        checks: list[dict[str, Any]] = []
        live_inventory: list[dict[str, Any]] = []
        overall_status = "SKIPPED_NO_RESOURCES" if not has_deployed else "LOCAL_ONLY"
    else:
        checks, live_inventory = verify_azure_resources(outputs)
        failed = any(c["status"] == "FAIL" for c in checks)
        overall_status = "FAIL" if failed else "PASS"

    report = {
        "timestamp_utc": now.isoformat(),
        "environment": args.env,
        "git": git_meta,
        "overall_status": overall_status,
        "terraform_outputs": outputs,
        "checks": checks,
        "live_inventory": live_inventory,
    }

    stamp = now.strftime("%Y%m%d_%H%M%SZ")
    json_path = report_dir / f"audit_{stamp}.json"
    md_path = report_dir / "latest_audit_report.md"

    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    md_text = build_markdown_report(report)
    md_path.write_text(md_text, encoding="utf-8")

    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with Path(step_summary).open("a", encoding="utf-8") as handle:
            handle.write("\n" + md_text)

    print("=== Post-Deployment Security Audit ===")
    print(f"Status      : {overall_status}")
    print(f"Commit      : {git_meta['commit_sha']} ({git_meta['branch']})")
    print(f"JSON Report : {json_path}")
    print(f"MD Report   : {md_path}")
    for c in checks:
        print(f"  [{c['status']}] {c['check']} ({c['target']}): {c['detail']}")

    return 1 if overall_status == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())

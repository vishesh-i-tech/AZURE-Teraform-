#!/usr/bin/env python3
"""Pre-Terraform YAML schema and static security policy validator.

Implements Layer 2 (Validation Layer) of the Azure IaC framework:
- Validates merged environment YAML settings before Terraform runs.
- Enforces CIDR, Azure naming, cross-resource reference, and security policies.
- Verifies Terraform storage module baseline controls remain intact.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml

FORBIDDEN_YAML_KEYS = {
    "vm_admin_password",
    "admin_password",
    "password",
    "client_secret",
    "secret_value",
    "connection_string",
    "access_key",
    "subscription_id",
}

ALLOWED_ACCOUNT_TIERS = {"Standard", "Premium"}
ALLOWED_REPLICATION_TYPES = {"LRS", "GRS", "RAGRS", "ZRS", "GZRS", "RAGZRS"}
ALLOWED_OS_DISK_TYPES = {
    "Standard_LRS",
    "StandardSSD_LRS",
    "Premium_LRS",
    "StandardSSD_ZRS",
    "Premium_ZRS",
}
RESERVED_WINDOWS_USERNAMES = {
    "administrator",
    "admin",
    "user",
    "user1",
    "test",
    "user2",
    "test1",
    "john",
    "123",
    "a",
    "actuser",
    "adm",
    "admin1",
    "admin2",
    "aspnet",
    "backup",
    "console",
    "david",
    "guest",
    "owner",
    "root",
    "server",
    "sql",
    "support",
    "support_388945a0",
    "sys",
    "test2",
    "test3",
    "user3",
    "user4",
    "user5",
    "video",
}

RG_NAME_RE = re.compile(r"^[A-Za-z0-9._\-()]{1,90}$")
STORAGE_NAME_RE = re.compile(r"^[a-z0-9]{3,24}$")
COMPUTER_NAME_RE = re.compile(r"^[A-Za-z0-9\-]{1,15}$")


@dataclass
class Finding:
    """Represents a single schema or policy check finding."""

    severity: str  # "ERROR" or "WARNING"
    category: str
    location: str
    message: str


def find_forbidden_keys(
    node: Any, file_name: str, prefix: str, findings: list[Finding]
) -> None:
    """Recursively detect forbidden secret or hardcoded credential keys in YAML."""
    if isinstance(node, dict):
        for key, value in node.items():
            key_str = str(key)
            path = f"{prefix}.{key_str}" if prefix else key_str
            if key_str.lower() in FORBIDDEN_YAML_KEYS:
                findings.append(
                    Finding(
                        severity="ERROR",
                        category="SecurityPolicy",
                        location=f"{file_name}:{path}",
                        message=(
                            f"Forbidden secret/credential key '{key_str}' in YAML. "
                            "Use Azure Key Vault or runtime variables instead."
                        ),
                    )
                )
            find_forbidden_keys(value, file_name, path, findings)
    elif isinstance(node, list):
        for idx, item in enumerate(node):
            find_forbidden_keys(item, file_name, f"{prefix}[{idx}]", findings)


def load_merged_settings(
    env_dir: Path, findings: list[Finding]
) -> tuple[dict[str, Any], list[str]]:
    """Load and merge settings*.yaml files in sorted order (matching locals.tf)."""
    if not env_dir.is_dir():
        findings.append(
            Finding(
                severity="ERROR",
                category="Configuration",
                location=str(env_dir),
                message=f"Environment directory does not exist: {env_dir}",
            )
        )
        return {}, []

    yaml_files = sorted(env_dir.glob("settings*.yaml"))
    if not yaml_files:
        findings.append(
            Finding(
                severity="ERROR",
                category="Configuration",
                location=str(env_dir),
                message="No settings*.yaml files found.",
            )
        )
        return {}, []

    merged: dict[str, Any] = {}
    loaded_names: list[str] = []
    for path in yaml_files:
        loaded_names.append(path.name)
        try:
            content = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            findings.append(
                Finding(
                    severity="ERROR",
                    category="YAMLSyntax",
                    location=path.name,
                    message=f"Invalid YAML syntax: {exc}",
                )
            )
            continue

        if content is None:
            continue
        if not isinstance(content, dict):
            findings.append(
                Finding(
                    severity="ERROR",
                    category="Schema",
                    location=path.name,
                    message="Top-level YAML structure must be a mapping/dictionary.",
                )
            )
            continue

        find_forbidden_keys(content, path.name, "", findings)
        merged.update(content)

    return merged, loaded_names


def validate_global_and_key_vault(
    settings: dict[str, Any], findings: list[Finding]
) -> None:
    """Validate global location, tags, and optional Key Vault configuration."""
    location = settings.get("location")
    if not isinstance(location, str) or not location.strip():
        findings.append(
            Finding(
                severity="ERROR",
                category="Schema",
                location="settings.location",
                message="Global 'location' must be a non-empty string.",
            )
        )

    tags = settings.get("tags")
    if tags is not None and (
        not isinstance(tags, dict)
        or any(not isinstance(k, str) or not isinstance(v, str) for k, v in tags.items())
    ):
        findings.append(
            Finding(
                severity="ERROR",
                category="Schema",
                location="settings.tags",
                message="'tags' must be a map of string keys to string values.",
            )
        )

    kv = settings.get("key_vault")
    if kv is not None:
        if not isinstance(kv, dict):
            findings.append(
                Finding(
                    severity="ERROR",
                    category="Schema",
                    location="settings.key_vault",
                    message="'key_vault' must be a mapping.",
                )
            )
            return
        if kv.get("enabled") is True:
            for field in ("name", "resource_group_name", "vm_admin_password_secret_name"):
                val = kv.get(field)
                if not isinstance(val, str) or not val.strip():
                    findings.append(
                        Finding(
                            severity="ERROR",
                            category="Schema",
                            location=f"settings.key_vault.{field}",
                            message=f"'{field}' is required when key_vault.enabled is true.",
                        )
                    )


def validate_resource_groups(
    settings: dict[str, Any], findings: list[Finding]
) -> set[str]:
    """Validate resource_groups definitions and return enabled RG keys."""
    rgs = settings.get("resource_groups", {})
    if not isinstance(rgs, dict):
        findings.append(
            Finding(
                severity="ERROR",
                category="Schema",
                location="settings.resource_groups",
                message="'resource_groups' must be a mapping.",
            )
        )
        return set()

    enabled_rgs: set[str] = set()
    for key, cfg in rgs.items():
        loc = f"resource_groups.{key}"
        if not isinstance(cfg, dict):
            findings.append(
                Finding("ERROR", "Schema", loc, "Resource group entry must be a mapping.")
            )
            continue
        if not cfg.get("enabled", False):
            continue

        rg_name = cfg.get("name", key)
        if (
            not isinstance(rg_name, str)
            or not RG_NAME_RE.match(rg_name)
            or rg_name.endswith(".")
        ):
            findings.append(
                Finding(
                    severity="ERROR",
                    category="Naming",
                    location=f"{loc}.name",
                    message=(
                        f"Invalid Azure resource group name '{rg_name}' "
                        "(1-90 valid characters, cannot end with '.')."
                    ),
                )
            )
        enabled_rgs.add(str(key))

    return enabled_rgs


def parse_ipv4_cidr(
    raw_cidr: Any, location: str, findings: list[Finding]
) -> ipaddress.IPv4Network | None:
    """Parse and validate an IPv4 CIDR string."""
    if not isinstance(raw_cidr, str):
        findings.append(
            Finding("ERROR", "Schema", location, f"CIDR must be a string, got {raw_cidr!r}.")
        )
        return None
    try:
        net = ipaddress.ip_network(raw_cidr, strict=False)
    except ValueError as exc:
        findings.append(Finding("ERROR", "Schema", location, f"Invalid CIDR '{raw_cidr}': {exc}"))
        return None
    if not isinstance(net, ipaddress.IPv4Network):
        findings.append(
            Finding("ERROR", "Schema", location, f"Expected IPv4 CIDR, got '{raw_cidr}'.")
        )
        return None
    return net


def validate_virtual_networks(
    settings: dict[str, Any], enabled_rgs: set[str], findings: list[Finding]
) -> dict[str, set[str]]:
    """Validate virtual networks, CIDRs, and subnets; return enabled subnet keys per VNet."""
    vnets = settings.get("virtual_networks", {})
    if not isinstance(vnets, dict):
        findings.append(
            Finding("ERROR", "Schema", "settings.virtual_networks", "'virtual_networks' must be a mapping.")
        )
        return {}

    enabled_subnets: dict[str, set[str]] = {}
    for vnet_key, cfg in vnets.items():
        loc = f"virtual_networks.{vnet_key}"
        if not isinstance(cfg, dict):
            findings.append(Finding("ERROR", "Schema", loc, "Virtual network entry must be a mapping."))
            continue
        if not cfg.get("enabled", False):
            continue

        rg_key = cfg.get("resource_group_key")
        if not isinstance(rg_key, str) or rg_key not in enabled_rgs:
            findings.append(
                Finding(
                    "ERROR",
                    "Reference",
                    f"{loc}.resource_group_key",
                    f"Missing or disabled resource_group_key '{rg_key}'.",
                )
            )

        raw_spaces = cfg.get("address_space")
        vnet_nets: list[ipaddress.IPv4Network] = []
        if not isinstance(raw_spaces, list) or not raw_spaces:
            findings.append(
                Finding("ERROR", "Schema", f"{loc}.address_space", "Non-empty address_space list is required.")
            )
        else:
            for idx, cidr in enumerate(raw_spaces):
                parsed = parse_ipv4_cidr(cidr, f"{loc}.address_space[{idx}]", findings)
                if parsed is not None:
                    vnet_nets.append(parsed)

        subnets = cfg.get("subnets", {})
        if not isinstance(subnets, dict):
            findings.append(
                Finding("ERROR", "Schema", f"{loc}.subnets", "'subnets' must be a mapping.")
            )
            continue

        enabled_for_vnet: set[str] = set()
        for sub_key, sub_cfg in subnets.items():
            sub_loc = f"{loc}.subnets.{sub_key}"
            if not isinstance(sub_cfg, dict):
                findings.append(Finding("ERROR", "Schema", sub_loc, "Subnet entry must be a mapping."))
                continue
            if not sub_cfg.get("enabled", False):
                continue

            prefixes = sub_cfg.get("address_prefixes")
            if not isinstance(prefixes, list) or not prefixes:
                findings.append(
                    Finding(
                        "ERROR",
                        "Schema",
                        f"{sub_loc}.address_prefixes",
                        "Non-empty address_prefixes list is required.",
                    )
                )
            else:
                for idx, cidr in enumerate(prefixes):
                    sub_net = parse_ipv4_cidr(
                        cidr, f"{sub_loc}.address_prefixes[{idx}]", findings
                    )
                    if sub_net is not None and vnet_nets:
                        if not any(sub_net.subnet_of(vnet_net) for vnet_net in vnet_nets):
                            findings.append(
                                Finding(
                                    "ERROR",
                                    "Schema",
                                    f"{sub_loc}.address_prefixes[{idx}]",
                                    f"Subnet CIDR '{sub_net}' is outside VNet address_space.",
                                )
                            )
            enabled_for_vnet.add(str(sub_key))

        enabled_subnets[str(vnet_key)] = enabled_for_vnet

    return enabled_subnets


def validate_storage_accounts(
    settings: dict[str, Any],
    enabled_rgs: set[str],
    allow_exceptions: bool,
    findings: list[Finding],
) -> None:
    """Validate storage account schema, naming, and TC07 security policies."""
    accounts = settings.get("storage_accounts", {})
    if not isinstance(accounts, dict):
        findings.append(
            Finding("ERROR", "Schema", "settings.storage_accounts", "'storage_accounts' must be a mapping.")
        )
        return

    for sa_key, cfg in accounts.items():
        loc = f"storage_accounts.{sa_key}"
        if not isinstance(cfg, dict):
            findings.append(Finding("ERROR", "Schema", loc, "Storage account entry must be a mapping."))
            continue
        if not cfg.get("enabled", False):
            continue

        name = cfg.get("name")
        if not isinstance(name, str) or not STORAGE_NAME_RE.match(name):
            findings.append(
                Finding(
                    "ERROR",
                    "Naming",
                    f"{loc}.name",
                    "Storage account 'name' must be 3-24 lowercase alphanumeric characters.",
                )
            )

        rg_key = cfg.get("resource_group_key")
        if not isinstance(rg_key, str) or rg_key not in enabled_rgs:
            findings.append(
                Finding(
                    "ERROR",
                    "Reference",
                    f"{loc}.resource_group_key",
                    f"Missing or disabled resource_group_key '{rg_key}'.",
                )
            )

        tier = cfg.get("account_tier", "Standard")
        if tier not in ALLOWED_ACCOUNT_TIERS:
            findings.append(
                Finding("ERROR", "Schema", f"{loc}.account_tier", f"Unsupported account_tier '{tier}'.")
            )

        repl = cfg.get("account_replication_type", "LRS")
        if repl not in ALLOWED_REPLICATION_TYPES:
            findings.append(
                Finding(
                    "ERROR",
                    "Schema",
                    f"{loc}.account_replication_type",
                    f"Unsupported account_replication_type '{repl}'.",
                )
            )

        has_exception = allow_exceptions or bool(cfg.get("allow_public_network_access_exception", False))
        if cfg.get("public_network_access_enabled", False) is True and not has_exception:
            findings.append(
                Finding(
                    "ERROR",
                    "SecurityPolicy",
                    f"{loc}.public_network_access_enabled",
                    "public_network_access_enabled must be false by default (TC07).",
                )
            )

        containers = cfg.get("containers", {})
        if isinstance(containers, dict):
            for c_key, c_cfg in containers.items():
                if not isinstance(c_cfg, dict):
                    findings.append(
                        Finding("ERROR", "Schema", f"{loc}.containers.{c_key}", "Container must be a mapping.")
                    )
                    continue
                access = c_cfg.get("container_access_type", "private")
                if access != "private":
                    findings.append(
                        Finding(
                            "ERROR",
                            "SecurityPolicy",
                            f"{loc}.containers.{c_key}.container_access_type",
                            f"Container access must be 'private', got '{access}'.",
                        )
                    )

        shares = cfg.get("file_shares", {})
        if isinstance(shares, dict):
            for s_key, s_cfg in shares.items():
                if not isinstance(s_cfg, dict):
                    findings.append(
                        Finding("ERROR", "Schema", f"{loc}.file_shares.{s_key}", "File share must be a mapping.")
                    )
                    continue
                quota = s_cfg.get("quota")
                if not isinstance(quota, int) or quota < 1 or quota > 102400:
                    findings.append(
                        Finding(
                            "ERROR",
                            "Schema",
                            f"{loc}.file_shares.{s_key}.quota",
                            f"File share quota must be an integer between 1 and 102400, got {quota!r}.",
                        )
                    )


def validate_virtual_machines(
    settings: dict[str, Any],
    enabled_rgs: set[str],
    enabled_subnets: dict[str, set[str]],
    findings: list[Finding],
) -> None:
    """Validate virtual machine definitions, computer_name limits, and network references."""
    vms = settings.get("virtual_machines", {})
    if not isinstance(vms, dict):
        findings.append(
            Finding("ERROR", "Schema", "settings.virtual_machines", "'virtual_machines' must be a mapping.")
        )
        return

    for vm_key, cfg in vms.items():
        loc = f"virtual_machines.{vm_key}"
        if not isinstance(cfg, dict):
            findings.append(Finding("ERROR", "Schema", loc, "VM entry must be a mapping."))
            continue
        if not cfg.get("enabled", False):
            continue

        rg_key = cfg.get("resource_group_key")
        if not isinstance(rg_key, str) or rg_key not in enabled_rgs:
            findings.append(
                Finding(
                    "ERROR",
                    "Reference",
                    f"{loc}.resource_group_key",
                    f"Missing or disabled resource_group_key '{rg_key}'.",
                )
            )

        vnet_key = cfg.get("vnet_key")
        subnet_key = cfg.get("subnet_key")
        if not isinstance(vnet_key, str) or vnet_key not in enabled_subnets:
            findings.append(
                Finding(
                    "ERROR",
                    "Reference",
                    f"{loc}.vnet_key",
                    f"Missing or disabled vnet_key '{vnet_key}'.",
                )
            )
        elif not isinstance(subnet_key, str) or subnet_key not in enabled_subnets[vnet_key]:
            findings.append(
                Finding(
                    "ERROR",
                    "Reference",
                    f"{loc}.subnet_key",
                    f"Missing or disabled subnet_key '{subnet_key}' under VNet '{vnet_key}'.",
                )
            )

        computer_name = cfg.get("computer_name")
        if computer_name is not None:
            if (
                not isinstance(computer_name, str)
                or not COMPUTER_NAME_RE.match(computer_name)
                or computer_name.isdigit()
            ):
                findings.append(
                    Finding(
                        "ERROR",
                        "Naming",
                        f"{loc}.computer_name",
                        (
                            f"Invalid Windows computer_name '{computer_name}' "
                            "(1-15 alphanumeric/hyphen characters, cannot be all digits)."
                        ),
                    )
                )

        admin_user = cfg.get("admin_username", "azureuser")
        if not isinstance(admin_user, str) or not admin_user.strip():
            findings.append(
                Finding("ERROR", "Schema", f"{loc}.admin_username", "admin_username must be non-empty.")
            )
        elif admin_user.strip().lower() in RESERVED_WINDOWS_USERNAMES:
            findings.append(
                Finding(
                    "ERROR",
                    "Schema",
                    f"{loc}.admin_username",
                    f"admin_username '{admin_user}' is reserved by Windows.",
                )
            )

        disk_type = cfg.get("os_disk_type", "Standard_LRS")
        if disk_type not in ALLOWED_OS_DISK_TYPES:
            findings.append(
                Finding("ERROR", "Schema", f"{loc}.os_disk_type", f"Unsupported os_disk_type '{disk_type}'.")
            )


def validate_terraform_security_baseline(
    repo_root: Path, findings: list[Finding]
) -> None:
    """Verify static module security controls and absence of hardcoded Terraform passwords."""
    sa_main = repo_root / "modules" / "storage_account" / "main.tf"
    if not sa_main.is_file():
        findings.append(
            Finding("ERROR", "SecurityPolicy", str(sa_main), "Missing storage_account module main.tf.")
        )
    else:
        text = sa_main.read_text(encoding="utf-8")
        if not re.search(r'min_tls_version\s*=\s*"TLS1_2"', text):
            findings.append(
                Finding(
                    "ERROR",
                    "SecurityPolicy",
                    str(sa_main),
                    'Storage module must enforce min_tls_version = "TLS1_2".',
                )
            )
        if not re.search(r"allow_nested_items_to_be_public\s*=\s*false", text):
            findings.append(
                Finding(
                    "ERROR",
                    "SecurityPolicy",
                    str(sa_main),
                    "Storage module must enforce allow_nested_items_to_be_public = false.",
                )
            )

    literal_pwd_re = re.compile(r'^\s*(?:vm_)?admin_password\s*=\s*"[^"]+"', re.MULTILINE)
    for folder in (repo_root / "terraform", repo_root / "modules"):
        if not folder.is_dir():
            continue
        for tf_file in sorted(folder.rglob("*.tf")):
            content = tf_file.read_text(encoding="utf-8")
            if literal_pwd_re.search(content):
                findings.append(
                    Finding(
                        "ERROR",
                        "SecurityPolicy",
                        str(tf_file.relative_to(repo_root)),
                        "Hardcoded literal password found in Terraform configuration.",
                    )
                )


def main() -> int:
    """Run all YAML schema and static security policy checks."""
    parser = argparse.ArgumentParser(
        description="Validate Azure IaC YAML settings and static security policies."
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
        help="Environment folder under environment/ (default: dev).",
    )
    parser.add_argument(
        "--allow-exceptions",
        action="store_true",
        help="Allow storage accounts with documented public network access exceptions.",
    )
    parser.add_argument(
        "--report-json",
        type=Path,
        default=None,
        help="Optional path to write JSON validation results.",
    )
    args = parser.parse_args()

    repo_root = args.repo_root.resolve()
    env_dir = repo_root / "environment" / args.env
    findings: list[Finding] = []

    settings, loaded_files = load_merged_settings(env_dir, findings)
    if settings:
        validate_global_and_key_vault(settings, findings)
        enabled_rgs = validate_resource_groups(settings, findings)
        enabled_subnets = validate_virtual_networks(settings, enabled_rgs, findings)
        validate_storage_accounts(settings, enabled_rgs, args.allow_exceptions, findings)
        validate_virtual_machines(settings, enabled_rgs, enabled_subnets, findings)

    validate_terraform_security_baseline(repo_root, findings)

    errors = [f for f in findings if f.severity == "ERROR"]
    status = "PASS" if not errors else "FAIL"

    print("=== Pre-Terraform YAML Schema & Security Policy Validation ===")
    print(f"Environment : {args.env}")
    print(f"Files loaded: {', '.join(loaded_files) if loaded_files else 'none'}")
    print(f"Status      : {status} ({len(errors)} error(s))")

    for finding in findings:
        print(f"  [{finding.severity}] ({finding.category}) {finding.location}: {finding.message}")

    if args.report_json is not None:
        args.report_json.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "environment": args.env,
            "files_loaded": loaded_files,
            "status": status,
            "error_count": len(errors),
            "findings": [asdict(f) for f in findings],
        }
        args.report_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""
Phase 0 Environment Auto-Detector (`preflight_detect.py`).

Non-destructively inspects available local CLIs (including whether `gmail` / `gws`
are actually signed into the target email(s)), mail bridges, runtime agent hints,
and optional local export filenames (never reading file contents or secret stores)
so the agent starts the onboarding interview with concrete facts.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from connectors.common import write_json_atomic  # noqa: E402

CLIS_TO_PROBE = (
    "gmail",
    "gws",
    "cursor-agent",
    "agent",
    "claude",
    "opencode",
    "codex",
    "agy",
    "op",
    "pass-cli",
    "bw",
    "keepassxc-cli",
    "himalaya",
    "mbsync",
    "offlineimap",
    "notmuch",
    "dig",
    "nslookup",
)

DOMAIN_SAFE_RE = re.compile(r"^[a-z0-9][a-z0-9.\-]{0,251}[a-z0-9]$")
EMAIL_RE = re.compile(r"[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,24}", re.I)

SENSITIVE_FILENAME_RE = re.compile(
    r"(client_secret|service[-_]?account|credentials|secret|token|apikey|api[-_]?key|"
    r"private[-_]?key|keyfile|auth\.json|id_rsa|id_ed25519)",
    re.I,
)
NON_EXPORT_JSON_NAMES = {
    "package.json",
    "package-lock.json",
    "tsconfig.json",
    "jsconfig.json",
    "manifest.json",
    "composer.json",
    "settings.json",
}
VAULT_NAME_RE = re.compile(r"(1password|bitwarden|protonpass|keepass|vault|passwords)", re.I)
TX_NAME_RE = re.compile(r"(bank|card|statement|transaction|revolut|wise|ledger|invoice)", re.I)
DATA_EXPORT_NAME_RE = re.compile(r"(takeout|gmail|proton|mail|mbox|export|archive|privacy)", re.I)

CONSUMER_PROVIDER_DOMAINS = {
    "gmail.com": "gmail",
    "googlemail.com": "gmail",
    "proton.me": "proton",
    "protonmail.com": "proton",
    "protonmail.ch": "proton",
    "pm.me": "proton",
    "icloud.com": "icloud",
    "me.com": "icloud",
    "mac.com": "icloud",
    "fastmail.com": "fastmail",
    "fastmail.fm": "fastmail",
    "yahoo.com": "yahoo",
    "ymail.com": "yahoo",
    "rocketmail.com": "yahoo",
    "outlook.com": "microsoft_365",
    "hotmail.com": "microsoft_365",
    "live.com": "microsoft_365",
    "msn.com": "microsoft_365",
}

PROVIDER_PROFILES: dict[str, dict[str, Any]] = {
    "gmail": {
        "label": "Gmail (Consumer)",
        "discovery_methods": ["google_takeout_mbox", "gmail_web_mcp", "imap_app_password"],
        "send_methods": ["smtp_app_password", "gmail_web_mcp"],
        "filter_method": "gmail_xml_filter",
        "verify_method": "gmail_cli_or_imap_readonly",
        "imap_host": "imap.gmail.com",
        "imap_port": 993,
        "smtp_host": "smtp.gmail.com",
        "smtp_port": 465,
        "smtp_ssl": True,
        "onboarding_tip": "Use authenticated gmail/gws CLI for the target account, Google Takeout (.mbox), Gmail Web MCP (header-only), or a 16-char Google App Password with 2FA (recommended <= 40-80 sends/day on personal @gmail.com).",
    },
    "google_workspace": {
        "label": "Google Workspace (Custom Domain)",
        "discovery_methods": ["google_takeout_mbox", "gmail_web_mcp", "imap_app_password"],
        "send_methods": ["smtp_app_password", "gmail_web_mcp"],
        "filter_method": "gmail_xml_filter",
        "verify_method": "gws_or_imap_readonly",
        "imap_host": "imap.gmail.com",
        "imap_port": 993,
        "smtp_host": "smtp.gmail.com",
        "smtp_port": 465,
        "smtp_ssl": True,
        "onboarding_tip": "Custom domain on Google MX detected: authenticated gws/gmail CLI or IMAP/SMTP with an App Password works out of the box; check Workspace admin policy if app passwords are restricted.",
    },
    "microsoft_365": {
        "label": "Microsoft 365 / Outlook",
        "discovery_methods": ["imap_oauth_or_app_password", "mbox_pst_export"],
        "send_methods": ["smtp_office365_starttls", "outlook_drafts_mcp"],
        "filter_method": "outlook_inbox_rule",
        "verify_method": "imap_readonly_or_web_mcp",
        "imap_host": "outlook.office365.com",
        "imap_port": 993,
        "smtp_host": "smtp.office365.com",
        "smtp_port": 587,
        "smtp_ssl": False,
        "onboarding_tip": "Microsoft 365 uses STARTTLS on smtp.office365.com:587; verify Authenticated SMTP is enabled if sending from a work tenant.",
    },
    "proton": {
        "label": "Proton Mail",
        "discovery_methods": ["proton_bridge_imap", "proton_export_mbox", "proton_web_mcp"],
        "send_methods": ["proton_bridge_smtp", "proton_web_mcp"],
        "filter_method": "proton_sieve_filter",
        "verify_method": "proton_bridge_imap_or_mcp",
        "imap_host": "127.0.0.1",
        "imap_port": 1143,
        "smtp_host": "127.0.0.1",
        "smtp_port": 1025,
        "smtp_ssl": False,
        "onboarding_tip": "Paid Proton plans can use local Proton Mail Bridge (127.0.0.1:1143/1025) for unattended drip + auto-Sieve; free webmail plans can use browser MCP or Proton Export Tool.",
    },
    "icloud": {
        "label": "iCloud Mail",
        "discovery_methods": ["imap_app_specific_password"],
        "send_methods": ["smtp_icloud_starttls"],
        "filter_method": "icloud_mail_rule",
        "verify_method": "imap_readonly",
        "imap_host": "imap.mail.me.com",
        "imap_port": 993,
        "smtp_host": "smtp.mail.me.com",
        "smtp_port": 587,
        "smtp_ssl": False,
        "onboarding_tip": "Generate an Apple ID app-specific password at appleid.apple.com for IMAP (imap.mail.me.com:993) and SMTP STARTTLS (:587).",
    },
    "fastmail": {
        "label": "Fastmail",
        "discovery_methods": ["imap_app_password", "mbox_export"],
        "send_methods": ["smtp_fastmail_ssl"],
        "filter_method": "fastmail_sieve_or_rule",
        "verify_method": "imap_readonly",
        "imap_host": "imap.fastmail.com",
        "imap_port": 993,
        "smtp_host": "smtp.fastmail.com",
        "smtp_port": 465,
        "smtp_ssl": True,
        "onboarding_tip": "Fastmail supports Sieve filters directly plus scoped IMAP/SMTP app passwords on port 993/465 SSL.",
    },
    "yahoo": {
        "label": "Yahoo Mail",
        "discovery_methods": ["imap_app_password", "mbox_export"],
        "send_methods": ["smtp_yahoo_ssl"],
        "filter_method": "yahoo_filter_rule",
        "verify_method": "imap_readonly",
        "imap_host": "imap.mail.yahoo.com",
        "imap_port": 993,
        "smtp_host": "smtp.mail.yahoo.com",
        "smtp_port": 465,
        "smtp_ssl": True,
        "onboarding_tip": "Create a Yahoo Account Security App Password for read-only IMAP scan (:993) and SSL SMTP (:465).",
    },
    "custom_imap": {
        "label": "Custom / Self-Hosted IMAP & SMTP",
        "discovery_methods": ["imap_readonly", "mbox_eml"],
        "send_methods": ["smtp_custom", "imap_drafts"],
        "filter_method": "sieve_or_server_rule",
        "verify_method": "imap_readonly",
        "imap_host": "",
        "imap_port": 993,
        "smtp_host": "",
        "smtp_port": 587,
        "smtp_ssl": False,
        "onboarding_tip": "Ask the user for IMAP/SMTP hostnames and create a 'Privacy Erasures' folder rule before batch sending.",
    },
}

LOCAL_BRIDGE_PORTS = {
    "proton_bridge_imap": ("127.0.0.1", 1143),
    "proton_bridge_smtp": ("127.0.0.1", 1025),
}

EXPORT_EXTENSIONS = {".mbox", ".mbx", ".eml", ".csv", ".json"}


def probe_tcp(host: str, port: int, timeout: float = 0.25) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def detect_agent_runtime() -> list[str]:
    hints: list[str] = []
    env_keys = set(os.environ.keys())
    if any(k.startswith("CLAUDE") for k in env_keys):
        hints.append("claude-code")
    if any(k.startswith("AGY") or k.startswith("ANTIGRAVITY") for k in env_keys):
        hints.append("antigravity")
    if any(k.startswith("OPENCODE") for k in env_keys):
        hints.append("opencode")
    if any(k.startswith("CURSOR") for k in env_keys):
        hints.append("cursor")
    if any(k.startswith("CODEX") for k in env_keys):
        hints.append("codex")
    return hints


def lookup_mx_hosts(domain: str, timeout: float = 2.0) -> list[str]:
    dom = domain.strip().lower().rstrip(".")
    if not DOMAIN_SAFE_RE.match(dom):
        return []
    dig = shutil.which("dig")
    if dig:
        try:
            res = subprocess.run([dig, "+short", "MX", dom], capture_output=True, text=True, timeout=timeout, shell=False)
            if res.returncode == 0 and res.stdout.strip():
                return [line.strip() for line in res.stdout.splitlines() if line.strip()]
        except (OSError, subprocess.SubprocessError):
            return []
    nslookup = shutil.which("nslookup")
    if nslookup:
        try:
            res = subprocess.run(
                [nslookup, "-type=mx", dom],
                capture_output=True,
                text=True,
                timeout=timeout,
                shell=False,
            )
            if res.returncode == 0 and res.stdout.strip():
                return [line.strip() for line in res.stdout.splitlines() if "mail exchanger" in line.lower()]
        except (OSError, subprocess.SubprocessError):
            return []
    return []


def _parse_gmail_auth_output(text: str, returncode: int, target_emails: list[str]) -> dict[str, Any]:
    lowered = text.lower()
    if "not logged in" in lowered or "no account" in lowered or "not authenticated" in lowered:
        return {
            "installed": True,
            "authenticated": False,
            "account": None,
            "matches_target_emails": [],
            "usable_for_target": False,
            "status_note": "Not logged in (run 'gmail auth login' for target account)",
        }
    match = EMAIL_RE.search(text)
    if match and returncode == 0:
        acct = match.group(0).strip().lower()
        matches = [e for e in target_emails if e == acct]
        usable = (not target_emails) or bool(matches)
        note = (
            f"Signed in as {acct} (matches target)"
            if usable
            else f"Signed in as {acct}, which does NOT match target {', '.join(target_emails)}"
        )
        return {
            "installed": True,
            "authenticated": True,
            "account": acct,
            "matches_target_emails": matches,
            "usable_for_target": usable,
            "status_note": note,
        }
    return {
        "installed": True,
        "authenticated": False,
        "account": None,
        "matches_target_emails": [],
        "usable_for_target": False,
        "status_note": "Unable to verify signed-in gmail account",
    }


def _parse_gws_auth_output(text: str, returncode: int, target_emails: list[str]) -> dict[str, Any]:
    start = text.find("{")
    end = text.rfind("}")
    data: dict[str, Any] = {}
    if start != -1 and end > start:
        try:
            parsed = json.loads(text[start:end + 1])
            if isinstance(parsed, dict):
                data = parsed
        except json.JSONDecodeError:
            data = {}
    user = str(data.get("user") or "").strip().lower() or None
    token_valid = bool(data.get("token_valid")) or bool(data.get("has_refresh_token"))
    authenticated = bool(user and token_valid and returncode == 0)
    raw_scopes = data.get("scopes")
    has_gmail_scope: bool | None = None
    if isinstance(raw_scopes, list) and raw_scopes:
        scopes_lower = [str(s).lower() for s in raw_scopes]
        has_gmail_scope = any("gmail" in s or "mail.google.com" in s for s in scopes_lower)

    if not authenticated or not user:
        return {
            "installed": True,
            "authenticated": False,
            "account": None,
            "has_gmail_scope": False if raw_scopes else None,
            "matches_target_emails": [],
            "usable_for_target": False,
            "status_note": "Not logged in or token invalid",
        }
    matches = [e for e in target_emails if e == user]
    account_ok = (not target_emails) or bool(matches)
    scope_ok = has_gmail_scope is not False
    usable = account_ok and scope_ok
    if not account_ok:
        note = f"Signed in as {user}, which does NOT match target {', '.join(target_emails)}"
    elif not scope_ok:
        note = f"Signed in as {user}, but OAuth scopes omit Gmail access"
    else:
        note = f"Signed in as {user} with Gmail access"
    return {
        "installed": True,
        "authenticated": True,
        "account": user,
        "has_gmail_scope": has_gmail_scope,
        "matches_target_emails": matches,
        "usable_for_target": usable,
        "status_note": note,
    }


def probe_cli_auth(clis: dict[str, bool], target_emails: list[str], timeout: float = 2.5) -> dict[str, dict[str, Any]]:
    """Inspect signed-in accounts for `gmail` and `gws` CLIs without reading mailbox contents."""
    targets = [e.strip().lower() for e in target_emails if "@" in e]
    result: dict[str, dict[str, Any]] = {}

    if not clis.get("gmail"):
        result["gmail"] = {
            "installed": False,
            "authenticated": False,
            "account": None,
            "matches_target_emails": [],
            "usable_for_target": False,
            "status_note": "CLI not installed",
        }
    else:
        gmail_bin = shutil.which("gmail") or "gmail"
        try:
            res = subprocess.run(
                [gmail_bin, "auth", "status"],
                capture_output=True,
                text=True,
                timeout=timeout,
                shell=False,
            )
            combined = f"{res.stdout or ''}\n{res.stderr or ''}".strip()
            result["gmail"] = _parse_gmail_auth_output(combined, res.returncode, targets)
        except (OSError, subprocess.SubprocessError):
            result["gmail"] = {
                "installed": True,
                "authenticated": False,
                "account": None,
                "matches_target_emails": [],
                "usable_for_target": False,
                "status_note": "gmail auth status timed out or failed",
            }

    if not clis.get("gws"):
        result["gws"] = {
            "installed": False,
            "authenticated": False,
            "account": None,
            "has_gmail_scope": None,
            "matches_target_emails": [],
            "usable_for_target": False,
            "status_note": "CLI not installed",
        }
    else:
        gws_bin = shutil.which("gws") or "gws"
        try:
            res = subprocess.run(
                [gws_bin, "auth", "status"],
                capture_output=True,
                text=True,
                timeout=timeout,
                shell=False,
            )
            combined = f"{res.stdout or ''}\n{res.stderr or ''}".strip()
            result["gws"] = _parse_gws_auth_output(combined, res.returncode, targets)
        except (OSError, subprocess.SubprocessError):
            result["gws"] = {
                "installed": True,
                "authenticated": False,
                "account": None,
                "has_gmail_scope": None,
                "matches_target_emails": [],
                "usable_for_target": False,
                "status_note": "gws auth status timed out or failed",
            }

    return result


def classify_email_provider_from_mx(domain: str, mx_hosts: list[str]) -> str:
    dom = domain.strip().lower().rstrip(".")
    if dom in CONSUMER_PROVIDER_DOMAINS:
        return CONSUMER_PROVIDER_DOMAINS[dom]

    joined = " ".join(str(h).lower() for h in mx_hosts)
    if "google.com" in joined or "googlemail.com" in joined:
        return "google_workspace"
    if "protection.outlook.com" in joined or "outlook.com" in joined or "hotmail.com" in joined:
        return "microsoft_365"
    if "protonmail.ch" in joined or "proton.ch" in joined:
        return "proton"
    if "icloud.com" in joined:
        return "icloud"
    if "messagingengine.com" in joined or "fastmail" in joined:
        return "fastmail"
    if "yahoodns.net" in joined or "yahoo.com" in joined:
        return "yahoo"
    return "custom_imap"


def _classify_export_kind(name: str, ext: str) -> tuple[str, int]:
    if ext in {".mbox", ".mbx", ".eml"}:
        return ("email_archive", 0)
    if VAULT_NAME_RE.search(name):
        return ("vault_export", 1)
    if TX_NAME_RE.search(name):
        return ("transactions_export", 2)
    if DATA_EXPORT_NAME_RE.search(name):
        return ("data_export", 3)
    if ext == ".csv":
        return ("unclassified_csv", 4)
    return ("unclassified_json", 5)


def _scan_exports_with_stats(scan_dir: Path | None) -> tuple[list[dict[str, Any]], int]:
    """List candidate export filenames and byte sizes only (never reads contents); excludes credential files."""
    if scan_dir is None or not scan_dir.exists() or not scan_dir.is_dir():
        return ([], 0)
    candidates: list[tuple[int, dict[str, Any]]] = []
    skipped_sensitive = 0
    for entry in sorted(scan_dir.iterdir()):
        if not entry.is_file():
            continue
        ext = entry.suffix.lower()
        if ext not in EXPORT_EXTENSIONS:
            continue
        lower_name = entry.name.lower()
        if SENSITIVE_FILENAME_RE.search(lower_name):
            skipped_sensitive += 1
            continue
        if ext == ".json" and lower_name in NON_EXPORT_JSON_NAMES:
            continue
        try:
            size = entry.stat().st_size
        except OSError:
            size = 0
        kind, rank = _classify_export_kind(entry.name, ext)
        candidates.append((rank, {
            "name": entry.name,
            "path": str(entry),
            "ext": ext,
            "likely_kind": kind,
            "size_bytes": size,
        }))
    candidates.sort(key=lambda pair: (pair[0], pair[1]["name"].lower()))
    return ([item for _, item in candidates[:30]], skipped_sensitive)


def scan_candidate_exports(scan_dir: Path | None) -> list[dict[str, Any]]:
    exports, _ = _scan_exports_with_stats(scan_dir)
    return exports


def build_preflight_report(
    scan_dir: Path | None = None,
    emails: list[str] | None = None,
    mx_lookup_fn: Callable[[str], list[str]] = lookup_mx_hosts,
    cli_auth_fn: Callable[[dict[str, bool], list[str]], dict[str, dict[str, Any]]] = probe_cli_auth,
) -> dict[str, Any]:
    clis = {name: bool(shutil.which(name)) for name in CLIS_TO_PROBE}
    bridges = {
        name: probe_tcp(host, port)
        for name, (host, port) in LOCAL_BRIDGE_PORTS.items()
    }
    exports, skipped_sensitive = _scan_exports_with_stats(scan_dir)
    normalized_emails = [e.strip().lower() for e in (emails or []) if "@" in e]
    cli_auth = cli_auth_fn(clis, normalized_emails)

    gws_auth = cli_auth.get("gws", {})
    gmail_auth = cli_auth.get("gmail", {})

    email_providers: list[dict[str, Any]] = []
    mx_cache: dict[str, list[str]] = {}
    for em in normalized_emails:
        dom = em.rsplit("@", 1)[-1].rstrip(".")
        if dom not in mx_cache:
            mx_cache[dom] = mx_lookup_fn(dom)
        provider = classify_email_provider_from_mx(dom, mx_cache[dom])
        profile = PROVIDER_PROFILES[provider]

        discovery_methods = list(profile["discovery_methods"])
        send_methods = list(profile["send_methods"])
        cli_warnings: list[str] = []

        if provider in {"gmail", "google_workspace"}:
            gws_ok = bool(
                gws_auth.get("authenticated")
                and (gws_auth.get("has_gmail_scope") is not False)
                and (em in gws_auth.get("matches_target_emails", []))
            )
            gmail_ok = bool(
                gmail_auth.get("authenticated")
                and (em in gmail_auth.get("matches_target_emails", []))
            )
            active_cli_disc: list[str] = []
            active_cli_send: list[str] = []
            if gws_ok:
                active_cli_disc.append("gws_cli")
                active_cli_send.append("gws_cli")
            elif clis.get("gws"):
                cli_warnings.append(f"gws CLI skipped for {em}: {gws_auth.get('status_note', 'not authenticated')}")
            if gmail_ok:
                active_cli_disc.append("gmail_cli_readonly")
                active_cli_send.append("gmail_cli")
            elif clis.get("gmail"):
                cli_warnings.append(f"gmail CLI skipped for {em}: {gmail_auth.get('status_note', 'not authenticated')}")
            discovery_methods = active_cli_disc + discovery_methods
            send_methods = active_cli_send + send_methods

        email_providers.append({
            "email": em,
            "domain": dom,
            "provider": provider,
            "label": profile["label"],
            "mx_hosts": mx_cache[dom],
            "discovery_methods": discovery_methods,
            "send_methods": send_methods,
            "filter_method": profile["filter_method"],
            "verify_method": profile["verify_method"],
            "imap": {"host": profile["imap_host"], "port": profile["imap_port"]},
            "smtp": {"host": profile["smtp_host"], "port": profile["smtp_port"], "ssl": profile["smtp_ssl"]},
            "cli_warnings": cli_warnings,
            "onboarding_tip": profile["onboarding_tip"],
        })

    recommended_email: list[str] = []
    warnings: list[str] = []
    if gws_auth.get("usable_for_target"):
        recommended_email.append("gws_cli")
    elif clis.get("gws"):
        warnings.append(f"gws CLI not recommended: {gws_auth.get('status_note', 'not authenticated for target')}")
    if gmail_auth.get("usable_for_target"):
        recommended_email.append("gmail_cli")
    elif clis.get("gmail"):
        warnings.append(f"gmail CLI not recommended: {gmail_auth.get('status_note', 'not authenticated for target')}")

    if bridges.get("proton_bridge_imap"):
        recommended_email.append("proton_bridge_imap")
    if any(p["provider"] in {"gmail", "google_workspace"} for p in email_providers):
        recommended_email.append("gmail_web_mcp")
    recommended_email.extend(["proton_web_mcp", "generic_imap", "mbox_eml"])

    if skipped_sensitive > 0:
        warnings.append(
            f"Excluded {skipped_sensitive} credential/secret filename(s) (OAuth client_secret, service_account, keys) from candidate_exports; never feed secrets to connectors."
        )

    recommended_vaults: list[str] = []
    if clis.get("op"):
        recommended_vaults.append("1password_cli")
    if clis.get("pass-cli"):
        recommended_vaults.append("protonpass_cli")
    if clis.get("bw"):
        recommended_vaults.append("bitwarden_cli")
    recommended_vaults.append("vault_csv_or_json")

    return {
        "python_version": platform.python_version(),
        "os": platform.system(),
        "agent_hints": detect_agent_runtime(),
        "clis": clis,
        "cli_auth": cli_auth,
        "local_bridges": bridges,
        "candidate_exports": exports,
        "skipped_sensitive_files": skipped_sensitive,
        "email_providers": email_providers,
        "recommended_connectors": {
            "email": recommended_email,
            "vaults": recommended_vaults,
            "transactions": ["transactions_csv_or_json"],
            "warnings": warnings,
        },
        "dns_tools_ready": bool(clis.get("dig") or clis.get("nslookup")),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Non-destructive Phase 0 environment auto-detector.")
    parser.add_argument("--scan-dir", type=Path, default=None, help="Optional directory to list candidate .mbox/.csv export filenames")
    parser.add_argument("--emails", nargs="+", default=[], help="Optional user email addresses to detect provider via MX")
    parser.add_argument("--out", type=Path, default=Path("preflight_report.json"), help="Output JSON report path")
    args = parser.parse_args()

    report = build_preflight_report(args.scan_dir, emails=args.emails)
    write_json_atomic(args.out.resolve(), report)
    found_clis = [k for k, v in report["clis"].items() if v]
    active_bridges = [k for k, v in report["local_bridges"].items() if v]
    providers = [f"{p['domain']}:{p['provider']}" for p in report["email_providers"]]
    print(
        f"Preflight complete -> {args.out} "
        f"(CLIs: {', '.join(found_clis) or 'none'}; "
        f"Bridges: {', '.join(active_bridges) or 'none'}; "
        f"Providers: {', '.join(providers) or 'none'}; "
        f"Candidate exports: {len(report['candidate_exports'])})"
    )


if __name__ == "__main__":
    main()

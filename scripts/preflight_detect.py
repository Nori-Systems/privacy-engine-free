#!/usr/bin/env python3
"""
Phase 0 Environment Auto-Detector (`preflight_detect.py`).

Non-destructively inspects available local CLIs, mail bridges, runtime agent hints,
and optional local export filenames (never reading file contents or secret stores)
so the agent starts the onboarding interview with concrete facts.
"""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import socket
import sys
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from connectors.common import write_json_atomic  # noqa: E402

CLIS_TO_PROBE = (
    "gmail",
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


def scan_candidate_exports(scan_dir: Path | None) -> list[dict[str, Any]]:
    """List candidate export filenames and byte sizes only (never reads contents)."""
    if scan_dir is None or not scan_dir.exists() or not scan_dir.is_dir():
        return []
    candidates: list[dict[str, Any]] = []
    for entry in sorted(scan_dir.iterdir()):
        if not entry.is_file():
            continue
        ext = entry.suffix.lower()
        if ext in EXPORT_EXTENSIONS:
            try:
                size = entry.stat().st_size
            except OSError:
                size = 0
            candidates.append({
                "name": entry.name,
                "path": str(entry),
                "ext": ext,
                "size_bytes": size,
            })
        if len(candidates) >= 50:
            break
    return candidates


def build_preflight_report(scan_dir: Path | None = None) -> dict[str, Any]:
    clis = {name: bool(shutil.which(name)) for name in CLIS_TO_PROBE}
    bridges = {
        name: probe_tcp(host, port)
        for name, (host, port) in LOCAL_BRIDGE_PORTS.items()
    }
    exports = scan_candidate_exports(scan_dir)

    recommended_email: list[str] = []
    if clis.get("gmail"):
        recommended_email.append("gmail_cli")
    if bridges.get("proton_bridge_imap"):
        recommended_email.append("proton_bridge_imap")
    recommended_email.extend(["proton_web_mcp", "generic_imap", "mbox_eml"])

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
        "local_bridges": bridges,
        "candidate_exports": exports,
        "recommended_connectors": {
            "email": recommended_email,
            "vaults": recommended_vaults,
            "transactions": ["transactions_csv_or_json"],
        },
        "dns_tools_ready": bool(clis.get("dig") or clis.get("nslookup")),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Non-destructive Phase 0 environment auto-detector.")
    parser.add_argument("--scan-dir", type=Path, default=None, help="Optional directory to list candidate .mbox/.csv export filenames")
    parser.add_argument("--out", type=Path, default=Path("preflight_report.json"), help="Output JSON report path")
    args = parser.parse_args()

    report = build_preflight_report(args.scan_dir)
    write_json_atomic(args.out.resolve(), report)
    found_clis = [k for k, v in report["clis"].items() if v]
    active_bridges = [k for k, v in report["local_bridges"].items() if v]
    print(
        f"Preflight complete -> {args.out} "
        f"(CLIs: {', '.join(found_clis) or 'none'}; "
        f"Bridges: {', '.join(active_bridges) or 'none'}; "
        f"Candidate exports: {len(report['candidate_exports'])})"
    )


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Local interactive triage server (`review_server.py`).

- Python 3 stdlib only, bound strictly to 127.0.0.1 (never exposed on LAN).
- Atomically updates ledger.csv (exact 16-column schema & row order preserved).
- Writes phase2_approved.json only when the user clicks "Lock & Approve Phase 2".
"""

from __future__ import annotations

import argparse
import csv
import errno
import json
import os
import sys
import threading
import webbrowser
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from connectors.common import (  # noqa: E402
    LEDGER_COLUMNS,
    PRIORITY1_ACTIONS,
    VALID_ACTION_TYPES,
    VALID_DECISIONS,
    is_mail_source,
    is_vault_source,
    ledger_lock,
    load_config,
    write_csv_atomic,
    write_json_atomic,
)

DEFAULT_HTML = SCRIPTS_DIR / "review.html"


def default_action_for_delete(row: dict[str, str]) -> str:
    sources = [s.strip() for s in row.get("sources", "").split("|") if s.strip()]
    has_vault = any(is_vault_source(s) for s in sources)
    has_mail = any(is_mail_source(s) for s in sources)
    category = row.get("category", "").strip().lower()
    if has_vault and has_mail:
        return "both"
    if has_vault:
        return "self_service_delete"
    if category == "newsletter":
        return "unsubscribe_only"
    return "gdpr_email"


def compute_counts(rows: list[dict[str, str]]) -> dict[str, int]:
    counts = {"total": len(rows), "KEEP": 0, "REVIEW": 0, "DELETE": 0, "priority1": 0, "approved": 0}
    for r in rows:
        dec = r.get("decision", "")
        if dec in counts:
            counts[dec] += 1
        if dec == "DELETE" and r.get("action_type", "") in PRIORITY1_ACTIONS:
            counts["priority1"] += 1
        if r.get("status", "") == "approved":
            counts["approved"] += 1
    return counts


def compute_status_counts(rows: list[dict[str, str]]) -> dict[str, int]:
    status_counts = {
        "requested": 0,
        "verified_deleted": 0,
        "needs_user_action": 0,
        "domain_dead": 0,
        "refused_legal_retention": 0,
        "overdue": 0,
        "device_guard": 0,
    }
    for r in rows:
        st = (r.get("status") or "").strip()
        if st in status_counts:
            status_counts[st] += 1
        if "[DEVICE_GUARD]" in (r.get("notes") or ""):
            status_counts["device_guard"] += 1
    return status_counts


def load_lifecycle_summary(workspace_dir: Path, rows: list[dict[str, str]]) -> dict[str, Any]:
    queued_count = 0
    queue_path = workspace_dir / "phase2" / "send_queue.json"
    if queue_path.exists():
        try:
            qdata = json.loads(queue_path.read_text(encoding="utf-8"))
            if isinstance(qdata, list):
                queued_count = len(qdata)
        except Exception:
            queued_count = 0

    quick_map: dict[str, dict[str, Any]] = {}
    quick_path = workspace_dir / "phase3" / "quick_verifications.json"
    if quick_path.exists():
        try:
            qitems = json.loads(quick_path.read_text(encoding="utf-8"))
            if isinstance(qitems, list):
                for item in qitems:
                    if not isinstance(item, dict):
                        continue
                    dom = str(item.get("domain") or "").strip().lower()
                    if not dom:
                        continue
                    urls = [
                        str(u).strip()
                        for u in (item.get("verification_urls") or [])
                        if str(u).strip().startswith("https://")
                    ]
                    otps = [str(c).strip() for c in (item.get("otp_codes") or []) if str(c).strip()]
                    quick_map[dom] = {
                        "verification_urls": urls,
                        "otp_codes": otps,
                        "device_guard": bool(item.get("device_guard")),
                    }
        except Exception:
            quick_map = {}

    return {
        "status_counts": compute_status_counts(rows),
        "queued_count": queued_count,
        "quick_verifications": quick_map,
    }


def open_browser_url(url: str, no_open: bool = False) -> bool:
    if no_open or os.environ.get("PE_NO_BROWSER", "").strip() == "1":
        return False
    try:
        timer = threading.Timer(0.25, lambda target_url: webbrowser.open(target_url, new=2), args=(url,))
        timer.daemon = True
        timer.start()
        return True
    except Exception:
        return False


class LedgerStore:
    """Thread-safe atomic reader/writer for ledger.csv and phase2_approved.json."""

    def __init__(self, ledger_path: Path, approval_path: Path, profile_label: str = "Personal Data Audit") -> None:
        self.ledger_path = ledger_path
        self.approval_path = approval_path
        self.profile_label = profile_label
        self._lock = threading.Lock()

    def _read_rows_unlocked(self) -> list[dict[str, str]]:
        with self.ledger_path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != LEDGER_COLUMNS:
                raise ValueError(f"Unexpected CSV header: {reader.fieldnames}")
            return [dict(row) for row in reader]

    def get_state(self) -> dict[str, Any]:
        with self._lock:
            rows = self._read_rows_unlocked()
            existing_approval = None
            if self.approval_path.exists():
                try:
                    existing_approval = json.loads(self.approval_path.read_text(encoding="utf-8"))
                except Exception:
                    existing_approval = None
            return {
                "profile_label": self.profile_label,
                "rows": rows,
                "counts": compute_counts(rows),
                "existing_approval": existing_approval,
                "lifecycle": load_lifecycle_summary(self.ledger_path.parent, rows),
            }

    def apply_updates(self, updates: list[dict[str, Any]]) -> dict[str, Any]:
        if not isinstance(updates, list) or not updates:
            raise ValueError("updates must be a non-empty list")

        by_domain: dict[str, dict[str, Any]] = {}
        for u in updates:
            if not isinstance(u, dict):
                raise ValueError("each update must be an object")
            dom = str(u.get("domain", "")).strip()
            dec = str(u.get("decision", "")).strip().upper()
            act = u.get("action_type")
            if not dom:
                raise ValueError("domain is required")
            if dec not in VALID_DECISIONS:
                raise ValueError(f"invalid decision: {dec}")
            if act is not None:
                act = str(act).strip()
                if act not in VALID_ACTION_TYPES:
                    raise ValueError(f"invalid action_type: {act}")
            by_domain[dom] = {"decision": dec, "action_type": act}

        with self._lock, ledger_lock(self.ledger_path):
            rows = self._read_rows_unlocked()
            updated_rows: list[dict[str, str]] = []
            for row in rows:
                dom = row.get("domain", "")
                if dom in by_domain:
                    spec = by_domain[dom]
                    new_dec = spec["decision"]
                    new_act = spec["action_type"]
                    row["decision"] = new_dec
                    if new_dec == "DELETE":
                        if new_act and new_act != "none":
                            row["action_type"] = new_act
                        elif row.get("action_type", "none") in ("", "none"):
                            row["action_type"] = default_action_for_delete(row)
                    else:
                        row["action_type"] = new_act if new_act else "none"
                        if row.get("status") == "approved":
                            row["status"] = "audited"
                    updated_rows.append(row)

            if updated_rows:
                write_csv_atomic(self.ledger_path, rows, LEDGER_COLUMNS)

            return {
                "ok": True,
                "updated": len(updated_rows),
                "updated_rows": [
                    {
                        "domain": r["domain"],
                        "decision": r["decision"],
                        "action_type": r["action_type"],
                        "status": r["status"],
                    }
                    for r in updated_rows
                ],
                "counts": compute_counts(rows),
                "saved_at": datetime.now(timezone.utc).isoformat(),
            }

    def approve_phase2(self, wave_mode: str) -> dict[str, Any]:
        if wave_mode not in ("wave1_only", "all_waves"):
            raise ValueError("wave_mode must be 'wave1_only' or 'all_waves'")

        with self._lock, ledger_lock(self.ledger_path):
            rows = self._read_rows_unlocked()
            approved_domains: list[str] = []

            for row in rows:
                is_delete = row.get("decision") == "DELETE"
                is_p1 = row.get("action_type") in PRIORITY1_ACTIONS
                should_approve = is_delete and (is_p1 if wave_mode == "wave1_only" else True)

                if should_approve:
                    row["status"] = "approved"
                    approved_domains.append(row["domain"])
                elif row.get("status") in ("", "approved"):
                    row["status"] = "audited"

            write_csv_atomic(self.ledger_path, rows, LEDGER_COLUMNS)
            counts = compute_counts(rows)
            approval_doc = {
                "approved_at": datetime.now(timezone.utc).isoformat(),
                "wave_mode": wave_mode,
                "counts": counts,
                "approved_count": len(approved_domains),
                "approved_delete_domains": approved_domains,
            }
            write_json_atomic(self.approval_path, approval_doc)
            return {"ok": True, "approval": approval_doc, "counts": counts}


def make_handler(store: LedgerStore, html_path: Path) -> type[BaseHTTPRequestHandler]:
    class ReviewHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            print(f"[review_server] {self.address_string()} - {format % args}")

        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json_body(self) -> dict[str, Any]:
            ctype = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
            if ctype != "application/json":
                raise ValueError("Content-Type must be application/json")
            origin = (self.headers.get("Origin") or "").strip()
            if origin:
                orig_host = (urlparse(origin).hostname or "").lower()
                if orig_host not in ("127.0.0.1", "localhost", "::1"):
                    raise ValueError(f"Cross-origin POST rejected: {orig_host or origin}")
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                raise ValueError("Invalid Content-Length")
            if length <= 0 or length > 5 * 1024 * 1024:
                raise ValueError("Invalid request body size")
            raw = self.rfile.read(length)
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("JSON body must be an object")
            return data

        def do_GET(self) -> None:
            path = urlparse(self.path).path
            if path in ("/", "/review.html"):
                if not html_path.exists():
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "review.html not found"})
                    return
                content = html_path.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(content)
                return

            if path == "/api/ledger":
                try:
                    self._send_json(HTTPStatus.OK, store.get_state())
                except Exception as exc:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            if path == "/api/update":
                try:
                    body = self._read_json_body()
                    self._send_json(HTTPStatus.OK, store.apply_updates(body.get("updates", [])))
                except ValueError as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                except Exception as exc:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
                return

            if path == "/api/approve":
                try:
                    body = self._read_json_body()
                    wave_mode = str(body.get("wave_mode", "wave1_only")).strip()
                    self._send_json(HTTPStatus.OK, store.approve_phase2(wave_mode))
                except ValueError as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                except Exception as exc:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})

    return ReviewHandler


def main() -> None:
    parser = argparse.ArgumentParser(description="Local Privacy Engine ledger review UI server.")
    parser.add_argument("--port", type=int, default=8765, help="Port on 127.0.0.1 (default: 8765)")
    parser.add_argument("--ledger", type=Path, default=Path("ledger.csv"), help="Path to ledger.csv")
    parser.add_argument("--approval-file", type=Path, default=Path("phase2_approved.json"), help="Path to phase2_approved.json")
    parser.add_argument("--config", type=Path, default=Path("config.json"), help="Optional config.json for profile header label")
    parser.add_argument("--html", type=Path, default=DEFAULT_HTML, help="Path to review.html")
    parser.add_argument("--no-open", action="store_true", help="Do not auto-open the review board in the browser")
    args = parser.parse_args()

    cfg = load_config(args.config)
    emails = cfg.get("user", {}).get("primary_emails") or []
    profile_label = ", ".join(emails[:2]) if emails else "Local Privacy Audit"

    store = LedgerStore(args.ledger.resolve(), args.approval_file.resolve(), profile_label=profile_label)
    handler_cls = make_handler(store, args.html.resolve())
    bound_port = args.port
    server: ThreadingHTTPServer | None = None
    for candidate_port in range(args.port, args.port + 21):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", candidate_port), handler_cls)
            bound_port = candidate_port
            break
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE:
                raise
    if server is None:
        print(f"ERROR: ports {args.port}-{args.port + 20} are all in use on 127.0.0.1; pass --port <free_port>.", file=sys.stderr)
        raise SystemExit(2)
    url = f"http://127.0.0.1:{bound_port}/"
    if bound_port != args.port:
        print(f"Port {args.port} already in use; opened interactive board on {url}")
    print(f"Privacy Engine interactive review board ready at {url}")
    open_browser_url(url, no_open=args.no_open)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down review server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

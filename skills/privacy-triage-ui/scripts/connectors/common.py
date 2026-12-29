#!/usr/bin/env python3
"""
Shared constants, domain canonicalization, PII scrubbing, and atomic file I/O
for Privacy Engine.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import csv
import email.utils
import json
import os
import re
import tempfile
import unicodedata
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import urlparse

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None  # type: ignore[assignment]
    import msvcrt
else:
    msvcrt = None  # type: ignore[assignment]

LEDGER_COLUMNS = [
    "service",
    "domain",
    "email_used",
    "sources",
    "category",
    "last_activity",
    "activity_count",
    "decision",
    "action_type",
    "status",
    "request_date",
    "dpo_email",
    "ticket_ref",
    "followup_due_30d",
    "verified_deleted_date",
    "notes",
]

VALID_DECISIONS = {"KEEP", "REVIEW", "DELETE"}
VALID_ACTION_TYPES = {"none", "self_service_delete", "gdpr_email", "both", "unsubscribe_only"}
PRIORITY1_ACTIONS = {"both", "self_service_delete"}

MAIL_SOURCE_NAMES = {"gmail", "protonmail", "imap", "mbox", "eml", "mail"}
VAULT_SOURCE_NAMES = {"1password", "protonpass", "bitwarden", "keepass", "csv_vault", "vault"}

MULTI_PART_TLDS = {
    "co.uk", "org.uk", "ac.uk", "gov.uk", "me.uk",
    "com.au", "net.au", "org.au", "edu.au",
    "co.il", "org.il", "gov.il", "ac.il",
    "co.jp", "ne.jp", "or.jp", "go.jp",
    "co.nz", "org.nz",
    "com.br", "org.br", "com.mx", "com.sg", "com.hk", "com.tr", "com.pl", "com.ua",
    "co.za", "co.kr", "co.in", "ac.in", "co.tz", "co.ke", "co.th", "co.id",
    "com.ar", "com.co", "com.pe", "com.my", "com.ph", "com.vn", "com.qa", "org.qa",
    "com.tn", "com.eg", "com.sa", "com.ae", "com.cy", "com.mt", "com.pt", "com.es",
    "gob.es", "gob.cl", "gob.mx", "gob.ar", "gouv.fr", "asso.fr",
    "admin.ch", "gv.at", "or.at", "com.cn", "com.tw", "gov.cn", "gov.ua",
}

DEFAULT_DOMAIN_ALIASES: dict[str, str] = {
    # Proton
    "protonmail.com": "proton.me",
    "protonmail.ch": "proton.me",
    "proton.ch": "proton.me",
    "protonvpn.com": "proton.me",
    "protonstatus.com": "proton.me",
    "pm.me": "proton.me",
    # Amazon
    "amazon.de": "amazon.com",
    "amazon.fr": "amazon.com",
    "amazon.co.uk": "amazon.com",
    "amazon.ch": "amazon.com",
    "amazon.it": "amazon.com",
    "amazon.es": "amazon.com",
    "amazon.ca": "amazon.com",
    "amazon.co.jp": "amazon.com",
    "amazonses.com": "amazon.com",
    # Apple
    "icloud.com": "apple.com",
    "me.com": "apple.com",
    "mac.com": "apple.com",
    "itunes.com": "apple.com",
    # Google
    "gmail.com": "google.com",
    "googlemail.com": "google.com",
    "youtube.com": "google.com",
    "youtu.be": "google.com",
    "google.ch": "google.com",
    "google.fr": "google.com",
    "google.de": "google.com",
    "google.co.uk": "google.com",
    # OpenAI / Anthropic
    "chatgpt.com": "openai.com",
    "claude.ai": "anthropic.com",
    # Microsoft
    "live.com": "microsoft.com",
    "outlook.com": "microsoft.com",
    "hotmail.com": "microsoft.com",
    "hotmail.fr": "microsoft.com",
    "office.com": "microsoft.com",
    "office365.com": "microsoft.com",
    "microsoftonline.com": "microsoft.com",
    # Meta
    "fb.com": "facebook.com",
    "facebookmail.com": "facebook.com",
    "meta.com": "facebook.com",
    # X
    "twitter.com": "x.com",
    # LinkedIn
    "e.linkedin.com": "linkedin.com",
    # PayPal / Revolut / Uber / Airbnb / Slack / OVH
    "paypal.ch": "paypal.com",
    "paypal.fr": "paypal.com",
    "paypal.de": "paypal.com",
    "paypal.co.uk": "paypal.com",
    "revolut.ch": "revolut.com",
    "ubereats.com": "uber.com",
    "airbnb.ch": "airbnb.com",
    "airbnb.fr": "airbnb.com",
    "airbnb.de": "airbnb.com",
    "airbnb.co.uk": "airbnb.com",
    "slackhq.com": "slack.com",
    "ovh.com": "ovhcloud.com",
    "ovh.net": "ovhcloud.com",
    "ovh.fr": "ovhcloud.com",
    "ovh.ch": "ovhcloud.com",
    # Swiss / EU public carriers
    "cff.ch": "sbb.ch",
    "ffs.ch": "sbb.ch",
    "poste.ch": "post.ch",
    "posta.ch": "post.ch",
    "swisspost.ch": "post.ch",
    "lufthansa-group.com": "lufthansa.com",
    "booking-lufthansa.com": "lufthansa.com",
    "milesandmore.com": "miles-and-more.com",
    "swisscom.com": "swisscom.ch",
    "notif-colissimo-laposte.info": "laposte.fr",
    "colissimo.fr": "laposte.fr",
}

PERSONAL_EMAIL_PROVIDERS = {
    "gmail.com", "googlemail.com", "hotmail.com", "hotmail.fr", "outlook.com",
    "outlook.fr", "outlook.de", "outlook.es", "outlook.co.uk",
    "live.com", "msn.com", "yahoo.com", "yahoo.fr", "yahoo.co.uk", "ymail.com",
    "icloud.com", "me.com", "mac.com", "protonmail.com", "protonmail.ch",
    "proton.me", "pm.me", "gmx.ch", "gmx.de", "gmx.net", "gmx.com", "web.de",
    "bluewin.ch", "hispeed.ch", "sunrise.ch", "swissonline.ch", "orange.fr",
    "wanadoo.fr", "free.fr", "sfr.fr", "laposte.net", "aol.com", "mail.com",
    "fastmail.com", "tutanota.com", "tuta.io", "hey.com", "zohomail.com",
    "wp.pl", "o2.pl", "onet.pl", "interia.pl", "tlen.pl",
    "googlegroups.com", "groups.google.com", "yahoogroups.com",
}

LEAK_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # IBANs (15-34 alphanumeric chars, optional spaces)
    (re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]){11,30}\b"), "[REDACTED-IBAN]"),
    # Credit card-like 13-19 digit sequences
    (re.compile(r"\b(?:\d[ -]*?){13,19}\b"), "[REDACTED-NUM]"),
    # Common API key / token prefixes
    (re.compile(r"\b(?:sk-|pk_|rk_|ghp_|gho_|glpat-|xox[baprs]-|AKIA|pe_)[A-Za-z0-9_.\-]{10,}\b"), "[REDACTED-KEY]"),
    # JWTs
    (re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\b"), "[REDACTED-JWT]"),
    # TOTP URIs
    (re.compile(r"otpauth://[^\s]+", re.IGNORECASE), "[REDACTED-TOTP]"),
    # Long hex tokens (>= 32 chars)
    (re.compile(r"\b[A-Fa-f0-9]{32,}\b"), "[REDACTED-TOKEN]"),
    # Swiss AHV/AVS numbers (756.XXXX.XXXX.XX)
    (re.compile(r"\b756\.\d{4}\.\d{4}\.\d{2}\b"), "[REDACTED-GOV-ID]"),
    # US SSN (XXX-XX-XXXX)
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED-SSN]"),
]


def normalize_ascii(text: str) -> str:
    """Fold accents/diacritics to ASCII for deduplication and matching."""
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def scrub_text(text: Any) -> str:
    """Redact potentially sensitive numbers, tokens, or URIs from output text."""
    if text is None:
        return ""
    s = str(text)
    if not s:
        return ""
    for pattern, repl in LEAK_PATTERNS:
        s = pattern.sub(repl, s)
    return re.sub(r"\s+", " ", s).strip()


def extract_root_domain(raw: str, custom_aliases: dict[str, str] | None = None) -> str:
    """Normalize a URL, email, or hostname into a canonical root domain."""
    if not raw:
        return ""
    s = str(raw).strip().lower()
    if "@" in s and "://" not in s:
        s = s.split("@")[-1]
    if "://" in s:
        parsed = urlparse(s)
        host = parsed.hostname or ""
    else:
        host = s.split("/")[0].split("?")[0].split("#")[0].split(":")[0]

    host = host.strip(".")
    if not host or "." not in host:
        return ""
    if (
        re.match(r"^\d{1,3}(\.\d{1,3}){3}$", host)
        or host == "localhost"
        or host.endswith(".local")
        or host == "ts.net"
        or host.endswith(".ts.net")
        or host.endswith(".invalid")
    ):
        return ""

    aliases = dict(DEFAULT_DOMAIN_ALIASES)
    if custom_aliases:
        aliases.update({k.lower().strip(): v.lower().strip() for k, v in custom_aliases.items()})

    if host in aliases:
        return aliases[host]

    parts = host.split(".")
    if len(parts) >= 3 and ".".join(parts[-2:]) in MULTI_PART_TLDS:
        root = ".".join(parts[-3:])
    elif len(parts) >= 2:
        root = ".".join(parts[-2:])
    else:
        root = host

    return aliases.get(root, root)


_LOCALIZED_MONTHS: dict[str, int] = {
    "jan": 1, "janv": 1, "janvier": 1, "january": 1, "januar": 1, "ene": 1, "enero": 1,
    "feb": 2, "fev": 2, "fevr": 2, "fevrier": 2, "february": 2, "februar": 2, "febrero": 2,
    "mar": 3, "mars": 3, "march": 3, "marz": 3, "maerz": 3, "marzo": 3,
    "apr": 4, "avr": 4, "avril": 4, "april": 4, "abr": 4, "abril": 4,
    "may": 5, "mai": 5, "mayo": 5,
    "jun": 6, "juin": 6, "june": 6, "juni": 6, "junio": 6,
    "jul": 7, "juil": 7, "juillet": 7, "july": 7, "juli": 7, "julio": 7,
    "aug": 8, "aou": 8, "aout": 8, "august": 8, "ago": 8, "agosto": 8,
    "sep": 9, "sept": 9, "septembre": 9, "september": 9, "septiembre": 9, "set": 9,
    "oct": 10, "octobre": 10, "okt": 10, "oktober": 10, "october": 10, "octubre": 10,
    "nov": 11, "novembre": 11, "november": 11, "noviembre": 11,
    "dec": 12, "decembre": 12, "dez": 12, "dezember": 12, "december": 12, "diciembre": 12,
}


def parse_date(val: Any) -> date | None:
    """Parse YYYY-MM-DD, ISO timestamps, RFC 2822 dates, DD.MM.YYYY, or unix timestamps."""
    if val is None or val == "":
        return None
    if isinstance(val, (int, float)):
        try:
            ts = val / 1000.0 if val > 1e12 else float(val)
            if ts <= 0:
                return None
            return datetime.fromtimestamp(ts, tz=timezone.utc).date()
        except Exception:
            return None

    s = str(val).strip()
    if not s:
        return None

    if re.fullmatch(r"\d{10,13}", s):
        return parse_date(int(s))

    m = re.match(r"^(\d{4})[-/](\d{2})[-/](\d{2})", s)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None

    m = re.match(r"^(\d{2})\.(\d{2})\.(\d{4})", s)
    if m:
        try:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            return None

    try:
        dt_obj = email.utils.parsedate_to_datetime(s)
        if dt_obj is not None:
            return dt_obj.date()
    except Exception:
        pass

    ascii_low = normalize_ascii(s).lower()
    # Day Month Year (e.g. "mar. 3 août 2027 10:35", "24 déc. 2026", "12. März 2025")
    m_dmy = re.search(r"(?:^|[\s,])(\d{1,2})\.?\s+([a-z]{3,12})\.?\s+(\d{4})\b", ascii_low)
    if m_dmy:
        month_num = _LOCALIZED_MONTHS.get(m_dmy.group(2))
        if month_num:
            try:
                return date(int(m_dmy.group(3)), month_num, int(m_dmy.group(1)))
            except ValueError:
                return None

    # Month Day[,] Year (e.g. "Dec 24, 2026", "févr. 14 2025")
    m_mdy = re.search(r"(?:^|[\s,])([a-z]{3,12})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", ascii_low)
    if m_mdy:
        month_num = _LOCALIZED_MONTHS.get(m_mdy.group(1))
        if month_num:
            try:
                return date(int(m_mdy.group(3)), month_num, int(m_mdy.group(2)))
            except ValueError:
                return None
    return None


def is_mail_source(source_name: str) -> bool:
    low = source_name.strip().lower()
    return low in MAIL_SOURCE_NAMES or low.startswith(("imap", "mbox", "eml", "gmail", "protonmail", "mail"))


def is_vault_source(source_name: str) -> bool:
    low = source_name.strip().lower()
    return low in VAULT_SOURCE_NAMES or low.startswith(("vault", "1password", "protonpass", "bitwarden", "keepass", "csv_vault"))


@contextmanager
def ledger_lock(ledger_path: Path) -> Iterator[None]:
    """Cross-process exclusive advisory lock around ledger.csv read-modify-write cycles."""
    lock_path = ledger_path.parent / f".{ledger_path.name}.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+b") as lock_file:
        if fcntl is not None:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
        elif msvcrt is not None:
            if lock_file.seek(0, os.SEEK_END) == 0:
                lock_file.write(b"0")
                lock_file.flush()
            lock_file.seek(0)
            msvcrt.locking(lock_file.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                lock_file.seek(0)
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            raise RuntimeError("No cross-process file locking primitive available on this platform")


def write_csv_atomic(path: Path, rows: list[dict[str, Any]], fieldnames: list[str] = LEDGER_COLUMNS) -> None:
    """Atomically write CSV via temp file + fsync + os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.stem}_", suffix=".csv.tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for r in rows:
                writer.writerow({col: r.get(col, "") for col in fieldnames})
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def write_json_atomic(path: Path, payload: Any) -> None:
    """Atomically write JSON via temp file + fsync + os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.stem}_", suffix=".json.tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def load_config(path: Path | None) -> dict[str, Any]:
    """Load config.json if provided and present; otherwise return safe defaults."""
    if path is None or not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))

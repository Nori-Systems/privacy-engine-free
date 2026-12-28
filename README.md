# Privacy Engine Free — Local `127.0.0.1` Account Triage & Preflight Skill

**Inspect who holds your data safely on `127.0.0.1` before sending a single GDPR / Swiss nFADP / UK GDPR / CCPA deletion request.**

This repository is the **MIT-licensed open-source companion** (1 of 6 skills) to **[Privacy Engine](https://privacy.norisystems.com/?utm_source=github&utm_medium=oss_readme)** by **Nori Systems GmbH** (`CHE-366.740.632`, Opfikon / Zürich, Switzerland).

- **100% stdlib Python 3.10+** — zero `pip` dependencies, zero telemetry, zero cloud calls
- **Strictly `127.0.0.1`** — never exposes your ledger on LAN
- **Atomic CSV updates & cross-process file locks** — keyboard triage (`j`/`k`/`1`/`2`/`3`) writes `ledger.csv` safely and locks `phase2_approved.json` before any outbound workflow starts
- **Cross-agent native** — works with Claude Code, OpenCode, Cursor, Codex, and Antigravity (`agy`)

---

## Install the Skill

```bash
npx skills add Nori-Systems/privacy-engine-free
```

Or clone directly and try the bundled synthetic 22-service demo ledger:

```bash
git clone https://github.com/Nori-Systems/privacy-engine-free.git
cd privacy-engine-free

# 1. Probe local mail/vault CLIs & Proton Bridge ports (non-destructive)
python3 scripts/preflight_detect.py

# 2. Launch the 127.0.0.1 triage board with synthetic demo data
python3 scripts/review_server.py \
  --port 8765 \
  --ledger demo/ledger.csv \
  --config demo/config.demo.json \
  --approval-file phase2_approved.json
```

Then open **`http://127.0.0.1:8765/`** in your browser.

---

## Open-Source Companion vs. Full Privacy Engine (`v1.1`)

| Capability | `privacy-engine-free` (MIT) | Full [Privacy Engine (`$49` once)](https://privacy.norisystems.com/?utm_source=github&utm_medium=oss_table) |
| :--- | :---: | :---: |
| Environment auto-detector (`preflight_detect.py`) | Yes | Yes |
| Local `127.0.0.1` triage UI + `phase2_approved.json` gate (`review_server.py`) | Yes | Yes |
| Read-only email discovery (`IMAP BODY.PEEK`, Gmail, Proton, `.mbox`/`.eml`) | — | Yes |
| Metadata-only vault & bank/card CSV discovery (RAM-only PII scrubbing) | — | Yes |
| **Evolving 58+ Vendor Erasure Playbook DB** (`DPO` email vs. `DSAR` portal vs. OTP) | — | Yes (free v1.x updates) |
| **35+ Corporate Parent `KEEP`-Collision Blocker** (never email your bank's parent) | — | Yes |
| Unattended paced drip (`40/hr`) + Proton Sieve / Gmail XML auto-filing | — | Yes |
| Day-30 verification (`--quick 7d` OTP sweep, Art. 12(6) anti-ID rebuttals, DPA notices) | — | Yes |

Get the complete 6-skill pack, evolving playbook database, and macOS/Linux/Windows 1-line installers at **[privacy.norisystems.com](https://privacy.norisystems.com/?utm_source=github&utm_medium=oss_footer)**.

---

*Privacy Engine prepares statutory erasure templates for your review and is not legal advice. Published by Nori Systems GmbH (`CHE-366.740.632`), Opfikon / Zürich, Switzerland.*

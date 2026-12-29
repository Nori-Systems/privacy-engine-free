# Privacy Triage UI

Review which companies hold your personal data in a clean visual browser board—marking what to **Keep**, **Review**, or **Delete**—right inside **Claude Code**, **Cursor**, **OpenCode**, **Codex**, or **Antigravity**.

[![skills.sh](https://www.skills.sh/b/Nori-Systems/privacy-engine-free)](https://skills.sh/Nori-Systems/privacy-engine-free)
![License: MIT](https://img.shields.io/badge/license-MIT-2D6A4F)

`privacy-triage-ui` is the free, open-source companion skill (`1 of 6`) from **[Privacy Engine](https://privacy.norisystems.com/?utm_source=github&utm_medium=oss_readme)** by **Nori Systems GmbH**.

![Privacy Triage Board preview](./assets/triage-board-preview.jpg)

## Installation

```bash
npx skills add Nori-Systems/privacy-engine-free
```

In **Claude Code**, you can also install via the native plugin marketplace:

```text
/plugin marketplace add Nori-Systems/privacy-engine-free
/plugin install privacy-triage-ui@privacy-engine-free
```

## Usage

Once installed, the skill triggers automatically when you ask your AI agent to review accounts or check your setup. You do not need to memorize terminal commands.

**Examples:**

```text
Open a sample account review board so I can see how privacy triage works
```

```text
Review my discovered accounts in an interactive browser board so I can pick what to keep and delete
```

```text
Check which email tools and password-manager exports I have ready on this computer
```

**Use when:**

- Sorting old accounts into **Keep**, **Review**, or **Delete** visually instead of editing a huge spreadsheet
- Requiring a hard human approval click (**Lock & Approve**) before any GDPR, Swiss nFADP, UK GDPR, or CCPA request can leave your computer
- Checking which local mail apps or vault exports are available without touching private email contents or secrets

## Highlights

- **Monochrome stationary-cursor `Queue` & `Undo` (`z`)** — fixed `40px` rows snap the next account directly under your cursor on every click (`1` Keep · `2` Review/hold · `3` Delete · `z` / `Cmd+Z` Undo), with Dark & Light monochrome modes
- **Explicit hover tooltips & interactive guide** — hover any button, column, or 1–2 word method signal for plain-English context (`Review` puts on hold with zero emails sent), plus clickable domains, **Portal ↗** buttons, and 1-click next-step copy prompts (you never look at raw CSV files)
- **Runs exclusively on your computer** — zero `pip` installs (stock Python `>= 3.10`), zero telemetry, zero cloud logins, never exposed on your local network
- **Bundled sample data** — try every feature immediately on a synthetic 22-service showcase

<details>
<summary>Run standalone from terminal (optional, no AI agent required)</summary>

```bash
git clone https://github.com/Nori-Systems/privacy-engine-free.git
cd privacy-engine-free

# 1. Check local mail / vault readiness (read-only)
python3 skills/privacy-triage-ui/scripts/preflight_detect.py

# 2. Auto-open the visual interactive review board with bundled sample data
python3 skills/privacy-triage-ui/scripts/review_server.py \
  --port 8765 \
  --ledger skills/privacy-triage-ui/demo/ledger.csv \
  --config skills/privacy-triage-ui/demo/config.demo.json \
  --approval-file phase2_approved.json
```

Your browser opens automatically (pass `--no-open` to skip auto-launch).

</details>

## Free Skill vs. Full Privacy Engine

| Capability | `privacy-engine-free` (MIT) | Full [Privacy Engine (`$49` once)](https://privacy.norisystems.com/?utm_source=github&utm_medium=oss_table) |
| :--- | :---: | :---: |
| Local mail & export readiness check | Yes | Yes |
| Visual Keep / Review / Delete board + human approval gate | Yes | Yes |
| Read-only discovery across Gmail, Proton Mail, IMAP & `.mbox` | — | Yes |
| Safe metadata discovery across 1Password, ProtonPass & Bitwarden | — | Yes |
| **145+ Vendor Erasure Playbook DB** (email vs. portal vs. OTP routes) | — | Yes |
| **58+ Corporate Parent Guard** (never delete your bank's parent company) | — | Yes |
| Auto-filing filters & paced batch delivery (`40/hr`, crash-safe) | — | Yes |
| 7-day OTP sweep, ID-demand rebuttals & Day-30 DPA notices | — | Yes |

Get the full 6-skill pack, evolving playbook database, and 1-line installers for macOS, Linux, and Windows at **[privacy.norisystems.com](https://privacy.norisystems.com/?utm_source=github&utm_medium=oss_footer)**.

## License

MIT — © [Nori Systems GmbH](https://privacy.norisystems.com/?utm_source=github&utm_medium=oss_license) (`CHE-366.740.632`), Opfikon / Zürich, Switzerland. Prepares requests for your review; not legal advice.

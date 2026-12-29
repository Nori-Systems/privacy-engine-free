---
name: privacy-triage-ui
description: "Open a visual Keep / Review / Delete board in your browser to sort old accounts before sending GDPR, Swiss nFADP, UK GDPR, or CCPA deletion requests. Includes a read-only setup check and sample account ledger."
---

# Privacy Triage UI (`privacy-triage-ui`)

Let the user review every service holding their data in an interactive HTML browser board—with clickable domains, guided next steps, and an explicit Lock & Approve button—before any deletion request is ever prepared or sent.

**Zero-CSV Rule:** Never show raw `ledger.csv` or `.json` files to the user, or ask them to inspect or edit a CSV spreadsheet manually. Always auto-open the interactive review board in their browser.

> Open-source companion (`1 of 6 skills`) to **[Privacy Engine by Nori Systems GmbH](https://privacy.norisystems.com/?utm_source=github&utm_medium=skill_md)**. The full pack adds automated read-only email & vault discovery, a 145+ vendor erasure playbook DB, 58+ corporate-parent collision guards, paced deletion delivery, and Day-30 follow-ups.

## Use When

- "Open a sample account review board so I can see how privacy triage works"
- "Review which companies hold my data in my browser so I can pick what to keep and delete"
- "Check what email clients or password exports are ready on my machine"
- Reviewing accounts before sending GDPR, Swiss nFADP, UK GDPR, or CCPA erasure requests

## Locate Bundled Scripts

Resolve paths relative to this `SKILL.md` file's directory (`<SKILL_DIR>`), for example `.claude/skills/privacy-triage-ui`, `~/.claude/skills/privacy-triage-ui`, `~/.config/opencode/skills/privacy-triage-ui`, `~/.cursor/skills/privacy-triage-ui`, `~/.codex/skills/privacy-triage-ui`, `~/.agents/skills/privacy-triage-ui`, `~/.gemini/config/skills/privacy-triage-ui`, or the repository checkout itself.

## Procedure

1. **(Optional) Check local mail & vault readiness (read-only metadata probe):**
   ```bash
   python3 "<SKILL_DIR>/scripts/preflight_detect.py" --out preflight.json
   ```
   Summarize what tools and exports exist cleanly without reading private files.

2. **Choose the audit file internally (never show raw CSV to the user):**
   - If the user's current folder already contains a generated `ledger.csv` (and `config.json`), pass those paths internally.
   - Otherwise, copy `<SKILL_DIR>/demo/ledger.csv` and `<SKILL_DIR>/demo/config.demo.json` into working files or pass them directly so the user can test the workflow risk-free.

3. **Launch the auto-opening browser review board:**
   ```bash
   python3 "<SKILL_DIR>/scripts/review_server.py" \
     --port 8765 \
     --ledger "<LEDGER_CSV>" \
     --config "<CONFIG_JSON>" \
     --approval-file phase2_approved.json
   ```
   `review_server.py` **automatically opens** the interactive board in the user's default browser (and chooses the next free port if `8765` is busy; pass `--no-open` only in headless tests). Share the printed `http://...` URL in case they close the tab and highlight what they can do right inside the page:
   - **Stationary-Cursor `Queue` & `Undo` (`z`):** Fixed `40px` monochrome rows (Dark/Light toggle) snap the next account directly under your cursor on every click (**`Keep`** `1` · **`Review`** `2` — puts on hold with zero emails sent · **`Delete`** `3` · `z`/`Cmd+Z` Undo · `j`/`k` move · `/` search)
   - **Explicit Hover Tooltips & Next-Step Guide:** Hover any button, column header, or 1–2 word method signal for plain-English context, and follow the **4-Step Lifecycle Guide** & 1-click copy prompts at the top of the page
   - **Clickable Domains & Portals:** Click any domain to inspect the site, or open **Portal ↗** / **Confirm ↗** links directly from the **Portals** tab; every decision saves automatically without editing any spreadsheet

4. **Human Approval Gate:**
   Wait until the user clicks **Lock & Approve** inside the browser board and copies their next-step confirmation back to chat before any outbound workflow. Stop the background server once review is finished.

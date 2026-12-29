---
name: privacy-triage-ui
description: "Open a visual Keep / Review / Delete board in your browser to sort old accounts before sending GDPR, Swiss nFADP, UK GDPR, or CCPA deletion requests. Includes a read-only setup check and sample account ledger."
---

# Privacy Triage UI (`privacy-triage-ui`)

Let the user review every service holding their data in a clean visual browser board—and lock an explicit approval file (`phase2_approved.json`) before any deletion request is ever prepared or sent.

Never ask the user to edit a multi-hundred-row `ledger.csv` manually.

> Open-source companion (`1 of 6 skills`) to **[Privacy Engine by Nori Systems GmbH](https://privacy.norisystems.com/?utm_source=github&utm_medium=skill_md)**. The full pack adds automated read-only email & vault discovery, a 58+ vendor erasure playbook DB, corporate-parent collision blocking, paced deletion delivery, and Day-30 follow-ups.

## Use When

- "Open a sample account review board so I can see how privacy triage works"
- "Open my ledger.csv in the browser so I can pick what to keep and delete"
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

2. **Choose the ledger to display:**
   - If the user's current folder contains `ledger.csv` (and `config.json`), use those paths.
   - Otherwise, copy `<SKILL_DIR>/demo/ledger.csv` and `<SKILL_DIR>/demo/config.demo.json` into a working file or run directly against the bundled sample ledger so the user can test the workflow risk-free.

3. **Launch the local browser review board:**
   ```bash
   python3 "<SKILL_DIR>/scripts/review_server.py" \
     --port 8765 \
     --ledger "<LEDGER_CSV>" \
     --config "<CONFIG_JSON>" \
     --approval-file phase2_approved.json
   ```
   Open `http://localhost:8765/` in the user's browser (or share that clickable local link) and highlight the quick controls:
   - Click **Keep**, **Review**, or **Delete** on any row (or press `j` / `k` to move and `1` / `2` / `3` to decide)
   - Use `/` to search and bulk buttons to sort filtered rows cleanly
   - Every decision saves automatically to `ledger.csv`

4. **Human Approval Gate:**
   Wait until the user clicks **Lock & Approve Phase 2** in the board (writing `phase2_approved.json`) and confirms in chat before moving on to any outbound workflow. Stop the background server once review is finished.

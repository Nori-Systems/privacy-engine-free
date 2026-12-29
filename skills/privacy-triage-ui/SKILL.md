---
name: privacy-triage-ui
description: "Phase 1.5 local interactive triage UI. Auto-opens review_server.py in the user's browser so they never see raw CSV files, sorts Keep / Review / Delete with clicks or keyboard shortcuts (j/k/1/2/3), clicks privacy portals, and follows the built-in interactive next-step guide."
---

# Interactive Browser Review Board (`privacy-triage-ui`)

**Zero-CSV Hard Rule:** Never show raw `ledger.csv` to the user, link CSV files in your reply, or ask the user to edit a spreadsheet by hand. Always present the interactive HTML review board.

## Procedure
1. Launch the zero-dependency local review server in the background (it automatically opens the interactive HTML page in the user's browser and falls back to the next free port if `8765` is busy):
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.local/share/privacy-engine}/scripts/review_server.py" --port 8765 --ledger ledger.csv --config config.json --approval-file phase2_approved.json
   ```
   *(Pass `--no-open` ONLY in headless/automated test environments.)*
2. Tell the user the interactive board is open in their browser (share the exact printed `http://...` URL so they can re-focus it anytime) and highlight what the page lets them do:
   - **Stationary-Cursor `Queue` & `Undo` (`z`):** Click **`Keep`** (`1`), **`Review`** (`2` — puts on hold with zero emails sent), or **`Delete`** (`3`) and the next account snaps into the exact same spot under their cursor; press `z` (`Cmd+Z`) to undo anytime, or toggle Dark/Light monochrome mode.
   - **Explicit Hover Tooltips & Next-Step Coach:** Hover any button, column, or 1–2 word method signal for plain-English context, and follow the built-in 4-step guide (**Triage -> Lock -> Send -> Verify**) with 1-click copy prompts.
   - **Clickable Domains & Portals:** Click any company domain to verify what it is, and open self-serve portals or confirmation links from the **Portals** tab.
   - **Auto-Save:** Every click saves automatically on their computer.
3. **Hard Stop Gate:** Wait until the user clicks **Lock & Approve** in the board and replies (e.g., copying the next prompt from the interactive guide). Stop the background server only after Phase 2/3 no longer needs live review or leave it running if they are clicking portal links in Phase 2/3.

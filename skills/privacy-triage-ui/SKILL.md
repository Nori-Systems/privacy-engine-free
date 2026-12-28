---
name: privacy-triage-ui
description: "Local interactive triage UI & preflight detector for personal data erasure ledgers. Launches review_server.py strictly on 127.0.0.1 so users triage Keep / Review / Delete decisions with keyboard shortcuts (j/k/1/2/3) and lock phase2_approved.json before sending any deletion requests."
---

# Local Interactive Triage UI (`privacy-triage-ui`)

Never ask the user to edit a multi-hundred-row `ledger.csv` by hand, and never send erasure requests without an explicit human-locked `phase2_approved.json`.

> Open-source companion (1 of 6 skills) from **[Privacy Engine by Nori Systems GmbH](https://privacy.norisystems.com/?utm_source=github&utm_medium=skill_md)**. The full commercial pack adds automated read-only email/vault/transaction discovery, an evolving 58+ vendor erasure playbook DB (`vendor-playbooks.json`), KEEP-parent collision blocking, unattended paced SMTP/Bridge drip (`40/hr`), and Day-30 DPA enforcement.

## Procedure

1. **(Optional) Check local mail & vault CLIs cleanly (read-only metadata probe):**
   ```bash
   python3 scripts/preflight_detect.py --out preflight.json
   ```
2. **Launch the zero-dependency local review server bound strictly to `127.0.0.1`:**
   ```bash
   python3 scripts/review_server.py \
     --port 8765 \
     --ledger demo/ledger.csv \
     --config demo/config.demo.json \
     --approval-file phase2_approved.json
   ```
3. **Give the user `http://127.0.0.1:8765/` and keyboard shortcuts:**
   - `j` / `k` (or arrow keys): navigate rows
   - `1` = `KEEP`, `2` = `REVIEW`, `3` = `DELETE` (every action auto-saves atomically to `ledger.csv`)
   - `/` focuses search; bulk filters mark visible slices
4. **Hard Stop Gate:** Wait until the user clicks **Lock & Approve Phase 2** in the UI (writing `phase2_approved.json`) and confirms in chat before any outbound deletion workflow runs.

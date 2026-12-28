# Personal Data Audit & Erasure Dashboard

**Audit Date:** `2026-12-19` | **Phase:** Phase 1 (Read-Only Audit) | **Ledger:** [ledger.csv](./ledger.csv)

> **2-Phase Safety Gate:** Zero emails or deletions have been sent. Triage and lock decisions in the local Review UI before running Phase 2.

## 1. Executive Summary

| Metric | Count |
| :--- | ---: |
| **Total Deduplicated Services** | **22** |
| `KEEP` (Protected & active) | 11 |
| `REVIEW` (Needs decision) | 2 |
| `DELETE` (Proposed for Phase 2) | 9 |

### Source Ingestion Coverage
| Source File | Raw Items |
| :--- | ---: |
| `gmail.json` | 16 |
| `transactions.json` | 3 |
| `vault_1password.json` | 8 |

### Breakdown by Category
| Category | Total | `KEEP` | `REVIEW` | `DELETE` |
| :--- | ---: | ---: | ---: | ---: |
| `ecommerce` | 3 | 1 | 0 | 2 |
| `finance` | 2 | 2 | 0 | 0 |
| `gov` | 1 | 1 | 0 | 0 |
| `health` | 1 | 1 | 0 | 0 |
| `infra` | 3 | 3 | 0 | 0 |
| `newsletter` | 1 | 0 | 0 | 1 |
| `other` | 2 | 0 | 2 | 0 |
| `saas` | 6 | 1 | 0 | 5 |
| `travel` | 3 | 2 | 0 | 1 |

### Proposed `DELETE` Action Types
| Action Type | Count |
| :--- | ---: |
| `both` | 2 |
| `self_service_delete` | 4 |
| `gdpr_email` | 2 |
| `unsubscribe_only` | 1 |

## 2. Proposed `DELETE` List (9 Services)

| Service | Domain | Category | Sources | Last Activity | Action | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Berlin Gadgets | `berlin-gadgets.de` | `ecommerce` | `gmail` | 2020-09-19 | `gdpr_email` | Inactive (>2 yrs, last 2020-09-19); email trail; mail:3; signals:order_receipt |
| Boutique Paris | `boutique-paris.fr` | `ecommerce` | `gmail` | 2021-06-15 | `gdpr_email` | Inactive (>2 yrs, last 2021-06-15); email trail; mail:4; signals:order_receipt |
| Daily Digest | `daily-digest-news.example` | `newsletter` | `gmail` | 2026-10-01 | `unsubscribe_only` | Marketing/newsletter sender (no login credentials); mail:42; signals:newsletter |
| HelloSign | `hellosign.com` | `saas` | `1password\|gmail` | 2020-11-05 | `both` | Inactive (>2 yrs, last 2020-11-05); saved login + email trail; mail:3; vault:1; signals:account_signup |
| Old Fitness App | `old-fitness-app.example` | `saas` | `1password\|gmail` | 2020-03-14 | `both` | Inactive (>2 yrs, last 2020-03-14); saved login + email trail; mail:5; vault:1; signals:account_signup |
| Social Archive | `flickr.com` | `saas` | `1password` | 2019-11-30 | `self_service_delete` | Inactive vault login (last 2019-11-30); vault:1 |
| Spanish Deals | `madrid-ofertas.es` | `saas` | `1password` | 2020-08-22 | `self_service_delete` | Inactive vault login (last 2020-08-22); vault:1 |
| Unused Forum | `retro-forum.example` | `saas` | `1password` | 2019-05-10 | `self_service_delete` | Trashed vault login; inactive since 2019-05-10; vault:1 |
| Travel Rail Legacy | `trainline.com` | `travel` | `1password` | 2021-07-12 | `self_service_delete` | Inactive vault login (last 2021-07-12); vault:1 |

## 3. `REVIEW` List (2 Services)

| Service | Domain | Category | Sources | Last Activity | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Cloud Notes | `cloud-notes-trial.example` | `other` | `gmail` | 2025-04-02 | Moderate recency (2025-04-02); confirm keep vs delete; mail:2; signals:account_signup |
| LEGACY STREAMING BOX | `tx:legacy-streaming-box` | `other` | `transactions` | 2021-04-10 | Transaction merchant only (last 2021-04-10); tx:4 |

## 4. `KEEP` Sanity-Check Summary (11 Services)

- **`ecommerce` (1):** Digitec (`digitec.ch`)
- **`finance` (2):** Revolut (`revolut.com`), UBS Switzerland (`ubs.com`)
- **`gov` (1):** Swiss Federal Portal (`admin.ch`)
- **`health` (1):** SWICA (`swica.ch`)
- **`infra` (3):** Dropbox (`dropbox.com`), GitHub (`github.com`), Northstar Labs HR (`northstar-labs.example`)
- **`saas` (1):** Spotify (`spotify.com`)
- **`travel` (2):** SBB (`sbb.ch`), SWISS (`swiss.com`)

# Unified data: ONE file for the whole pack

`python3 chase/unify.py [--check]` reads the whole Keane & Keith pack (`KK_PACK`, default `~/Desktop/Hackthon/kk`) and writes
`chase/data/` (git-ignored, rebuilt in ~3 s):

| File | What |
|---|---|
| `unified.jsonl` | **The canonical file.** One JSON record per line, sorted, byte-identical on every run |
| `unified.db` | SQLite built from it (`records` table + index on client/kind/date) for queries and the app |
| `run-log.json` | counts per client/kind, duplicates removed, unreadable files, SHA-256 of `unified.jsonl` |

`--check` builds twice and prints `second run identical: True`: the idempotency proof for the judges.

## Record envelope (every kind)
`uid` (stable, `client:kind:id`) · `kind` (`transaction | document | message | platform_row | query`) · `client` (null for firm files) ·
`period` (`open` Sep-Nov | `this-week` | `worked-example` | `firm`) · `date` (ISO) · `amount_pence` (integer, + in / - out, null if none) ·
`currency` · `text` (searchable) · `attrs` (kind-specific) · `source` (`file` + `row` | `line` | `pages`) · `file_sha256` · `also_in` (other files holding the same record).

| kind | attrs |
|---|---|
| transaction | id, counterparty, type, account, status (Pending/Booked), layout |
| document | folder, number, amounts_pence[], text_extracted, unreadable+reason (photos, xlsx, docx, opus are recorded but not read yet) |
| message | channel (`email` / `whatsapp` / `voice-note`), sender, subject, message_id, in_reply_to, attachments, audio_stem, sent_in_chat |
| platform_row | platform (stripe/shopify/etsy/till/...), columns (the raw row) |
| query | item_no, sent_by, channel, status, as_of (Tom/Fiona's open questions of 30 Nov) |

## Known gaps (honest)
- 202 photos (`jpg`) are records flagged `unreadable`; receipts that only exist as photos are not read (needs OCR/vision).
- 12 xlsx and 2 docx are listed, not parsed. Client spreadsheets/stocktakes are not in the unified text yet.
- `Link` (document <-> bank line) and `open items` are derived by `discover.py` and are not yet stored back into this file.
- Platform rows take their amount from the first of Net/Total/Amount/Gross columns: check per platform before relying on it.

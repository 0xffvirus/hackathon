# Unified data (from Ammar) — read this first

**One file, one shape:** `unified/data/unified.jsonl` (12,595 records, one JSON object per line) holds the whole Keane & Keith pack:
bank lines, documents, messages (email / WhatsApp / voice-note transcripts), platform rows (Stripe, Shopify, Etsy, TillPoint...) and the firm's 16 open questions.

Rebuild (3 s, needs only Python + pymupdf, reads `./pack`): `python3 unified/unify.py --check`
`--check` builds twice and prints `second run identical: True` (same bytes both times: proof that importing twice does not duplicate).
`unified.db` (SQLite) is built from the same run but not committed (git-ignored); `run-log.json` has the counts and the SHA-256.

## Record shape
`uid` (stable) · `kind` (`transaction | document | message | platform_row | query`) · `client` (null = firm file) · `period` (`open` Sep-Nov, `this-week`, `worked-example`, `firm`) ·
`date` (ISO) · `amount_pence` (integer, + in / - out, null if none) · `currency` · `text` · `attrs` (per kind) · `source` (`file` + `row` / `line` / `pages`) · `file_sha256` · `also_in`.
Per-kind `attrs` are listed in `UNIFIED.md`.

## For Bahaa
- `wafy/` reads the pack directly and does not use this file. Nothing here changes your engine; it is a flat, queryable copy to cross-check item counts, to feed Devin sessions, or as a fallback reader. Use it if useful, ignore it if not.
- Voice-note transcripts are merged with the WhatsApp line that carried the note (one record, `attrs.sent_in_chat` says where). WhatsApp full-history exports repeat old messages: 218 duplicates were removed (same client+date+time+sender+text).
- Money is `amount_pence` (int) everywhere. The starter's `bank_lines.jsonl` amounts are floats; they were converted via Decimal.

## For Musa
- Every message you may want to show on screen (email, chat, voice transcript) is in `kind=message` with `source.file` and line/row, so a video shot can open the exact source.
- Jordan Lee's records: his assistant's email (`attrs.sender` contains the assistant), his WhatsApp text and the voice-note transcript are all there for the £3,000 conflict.

## Not done / known gaps (be careful)
- **202 photos (jpg) are listed as `unreadable`, not read.** Bahaa's `wafy/readers.py` has OCR; this file does not. Do not conclude a receipt is missing from this file alone.
- 12 xlsx and 2 docx are listed, not parsed (except the firm's query list, which is parsed). 5 `.opus` files are listed; their transcripts are used instead.
- Message attachments (e.g. a PDF sent in WhatsApp) are recorded by file name only; their content is in `document` records only if the PDF itself is in the pack.
- Platform rows take the amount from the first of Net / Total / Amount / Gross found; per-platform correctness is not verified.
- No matching, "open items" or links between document and bank line here; that is `wafy/chase.py`.
- Derived from the pack as released (v1.0). It includes `worked-example` and `open` (Sep-Nov) periods: filter on `period` before counting `this-week` items.
- The pack is CC BY 4.0 synthetic data; the repo is going public, so check with Bahaa that publishing this derived file is fine (the pack itself is git-ignored).

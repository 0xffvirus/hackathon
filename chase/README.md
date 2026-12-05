# chase/ (Ammar): Chase route, Level 1 on raw files

Reads a client's raw pack files (pymupdf for PDF text, stdlib for the rest) and works out what is missing by itself.
Data pack: https://github.com/1337Xcode/alfrd-keane-keith-pack/releases (unzip, then `export KK_PACK=/path/to/unzipped`).

    python3 chase/docs.py marram-moth        # index the client's PDFs (cached)
    python3 chase/discover.py marram-moth    # bank lines with no supporting document, each with source file:row
    python3 chase/extra.py marram-moth       # Shopify payouts that are not plain sales; customs months with no PVA statement
    python3 chase/message.py                 # ONE message, max 3 questions, evidence ids per question; HMRC items go to Fiona

Code decides what is missing; no model is involved yet, so no figure can be invented. Started after the 10:00 brief.
Synthetic data: "Keane & Keith synthetic data, Alfrd" (CC BY 4.0).

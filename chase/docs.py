"""Read every supporting document of one client into plain records with a source reference.
Standard library + pymupdf (PDF text). Result cached in chase/cache/<client>-docs.json."""
import json, os, re, sys, glob
import pymupdf
PACK = os.environ.get("KK_PACK", os.path.expanduser("~/Desktop/Hackthon/kk"))
CACHE = os.path.join(os.path.dirname(__file__), "cache"); os.makedirs(CACHE, exist_ok=True)
MONEY = re.compile(r"(?<![\d.])£?\s?(\d+(?:,\d{3})*\.\d{2})(?!\d)")
SKIP_DIRS = {"bank", "whatsapp", "email", "stripe", "till", "etsy", "shopify", "exports", "spreadsheet"}

def pence(s): return int(s.replace(",", "").replace(".", ""))

def pdf_docs(client):
    out = []
    root = os.path.join(PACK, "clients", client)
    for f in sorted(glob.glob(root + "/**/*.pdf", recursive=True)):
        rel = os.path.relpath(f, PACK)
        if any(p in SKIP_DIRS for p in rel.split(os.sep)[2:-1]): continue
        try:
            d = pymupdf.open(f); text = "\n".join(p.get_text() for p in d)
        except Exception as e:
            out.append(dict(file=rel, kind=rel.split(os.sep)[2], error=str(e), amounts=[], text="")); continue
        amounts = sorted({pence(m.group(1)) for m in MONEY.finditer(text)})
        out.append(dict(file=rel, kind=rel.split(os.sep)[2], pages=len(d), amounts=amounts, text=re.sub(r"\s+", " ", text)[:4000],
                        scanned=(len(text.strip()) < 30)))
    return out

def load(client, refresh=False):
    p = os.path.join(CACHE, f"{client}-docs.json")
    if os.path.exists(p) and not refresh: return json.load(open(p))
    docs = pdf_docs(client); json.dump(docs, open(p, "w")); return docs

if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else "marram-moth"
    d = load(c, refresh=True); print(c, len(d), "pdfs;", sum(1 for x in d if x.get("scanned")), "without text")
    import collections; print(collections.Counter(x["kind"] for x in d))

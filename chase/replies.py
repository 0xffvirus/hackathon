"""Level 2: read this week's replies (email, WhatsApp, voice-note transcripts) and update the open questions.
The model only maps a reply to the numbered questions Fiona/Tom asked. Everything it returns is validated by code:
unknown item numbers, quotes that are not in the source message, and figures that appear in neither the question nor the quote are rejected.
Usage: python3 replies.py [client|all]"""
import json, os, re, sqlite3, sys, urllib.request, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__)); DB = os.path.join(HERE, "data", "unified.db")
MODEL = os.environ.get("WAFY_MODEL", "claude-sonnet-5-5")
def key():
    if os.environ.get("ANTHROPIC_API_KEY"): return os.environ["ANTHROPIC_API_KEY"]
    p = os.path.join(HERE, ".env")
    if os.path.exists(p):
        for l in open(p):
            if l.startswith("ANTHROPIC_API_KEY="): return l.split("=", 1)[1].strip()

TOOL = dict(name="record_updates", description="Record, for EACH numbered question, what this week's messages establish.",
    input_schema=dict(type="object", required=["updates"], properties=dict(updates=dict(type="array", items=dict(type="object",
        required=["item_no", "status", "evidence_quote", "source_uid", "claim_by", "summary", "needs_fiona"],
        properties=dict(item_no=dict(type="integer"),
            status=dict(type="string", enum=["closed", "partial", "open", "conflict"], description="closed = fully answered; partial = answered in part or needs a document; open = not addressed; conflict = two sources disagree"),
            evidence_quote=dict(type="string", description="Exact words copied from ONE message that support the status. Empty only if status is open."),
            source_uid=dict(type="string", description="uid of the message the quote comes from. Empty only if status is open."),
            claim_by=dict(type="string", enum=["client", "client_assistant", "none"]),
            summary=dict(type="string", description="One short sentence: what was answered and what is still missing. No new figures."),
            needs_fiona=dict(type="boolean", description="true if the answer is contradictory, comes only from an AI assistant, or needs a professional judgement")))))))

SYSTEM = """You help a UK accounting firm chase clients. You get the numbered open questions the firm sent a client, and the messages received since.
Decide for each question what the messages establish. Rules: use only the messages given; never invent a figure; quote exact words; if a question is not addressed, status is open;
an answer from the client's AI assistant is NOT the client's own word (claim_by=client_assistant) and must not close a question about money by itself; if the assistant and the client disagree, status is conflict and needs_fiona is true;
a promise to send something later ("I'll look tonight") is partial, not closed."""

def load(client):
    con = sqlite3.connect(DB)
    qs = [json.loads(r[0]) for r in con.execute("select json from records where kind='query' and client=? order by json_extract(json,'$.attrs.item_no')", (client,))]
    ms = [json.loads(r[0]) for r in con.execute("select json from records where kind='message' and client=? and date>='2026-12-01' order by date, json_extract(json,'$.attrs.time')", (client,))]
    return qs, [m for m in ms if m["text"]]

def call(client):
    qs, ms = load(client)
    if not qs: return []
    qtxt = "\n".join(f"Q{q['attrs']['item_no']} (sent {q['date']} by {q['attrs']['sent_by']} via {q['attrs']['channel']}): {q['text']}" for q in qs)
    mtxt = "\n".join(f"[uid={m['uid']}] {m['date']} {m['attrs'].get('channel')} from {m['attrs'].get('sender', '?')}: {m['text'][:1500]}" for m in ms)
    body = json.dumps(dict(model=MODEL, max_tokens=1500, system=SYSTEM, tools=[TOOL], 
                           messages=[dict(role="user", content=f"Open questions:\n{qtxt}\n\nMessages received since 1 December (call record_updates once with one entry per question):\n{mtxt}")])).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", body, {"x-api-key": key(), "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try: r = json.load(urllib.request.urlopen(req, timeout=90))
    except urllib.error.HTTPError as e: raise SystemExit(f"API {e.code}: {e.read()[:400].decode()}")
    ups = next(c["input"]["updates"] for c in r["content"] if c["type"] == "tool_use")
    return validate(qs, ms, ups)

NUM = re.compile(r"\d[\d,]*\.?\d*")
def validate(qs, ms, ups):
    by_no = {q["attrs"]["item_no"]: q for q in qs}; by_uid = {m["uid"]: m for m in ms}; out = []; seen = set()
    for u in ups:
        v = dict(u); v["rejected"] = []
        q = by_no.get(u["item_no"])
        if not q or u["item_no"] in seen: continue
        seen.add(u["item_no"]); m = by_uid.get(u["source_uid"])
        if u["status"] != "open":
            if not m: v["rejected"].append("source_uid not found"); 
            elif u["evidence_quote"].strip().lower() not in m["text"].lower(): v["rejected"].append("quote is not in the source message")
            else: v["source"] = m["source"]
            known = set(NUM.findall(q["text"] + " " + (m["text"] if m else "")))
            bad = [n for n in NUM.findall(u["summary"]) if n not in known and n.replace(",", "") not in {k.replace(",", "") for k in known}]
            if bad: v["rejected"].append(f"summary has figures not in the evidence: {bad}")
            if u["claim_by"] == "client_assistant" and u["status"] == "closed": v["rejected"].append("assistant alone cannot close"); v["status"] = "conflict"; v["needs_fiona"] = True
        if v["rejected"] and u["status"] != "open": v["status_before_validation"] = v["status"]; v["status"] = "partial" if m else "open"; v["needs_fiona"] = True
        v["question"] = q["text"]; out.append(v)
    for n, q in by_no.items():
        if n not in seen: out.append(dict(item_no=n, status="open", evidence_quote="", source_uid="", claim_by="none", summary="No message addresses this.", needs_fiona=False, rejected=[], question=q["text"]))
    return sorted(out, key=lambda x: x["item_no"])

if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    for c in (["larkhall", "hughes", "carter", "marram-moth", "jordan-lee"] if which == "all" else [which]):
        print(f"\n===== {c}")
        for u in call(c):
            print(f" Q{u['item_no']} {u['status'].upper():8} fiona={'Y' if u['needs_fiona'] else 'n'} by={u['claim_by']:16} | {u['summary']}" + (f"  !! {u['rejected']}" if u["rejected"] else ""))
            if u["evidence_quote"]: print(f"      \"{u['evidence_quote'][:110]}\"")

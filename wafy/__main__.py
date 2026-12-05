import argparse
import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from . import close


def default(o):
    if isinstance(o, Decimal):
        return str(o)
    if isinstance(o, (date, datetime)):
        return o.isoformat()
    raise TypeError(type(o))


def main():
    ap = argparse.ArgumentParser(prog="wafy", description="Close a client's quarter from the pack's raw files.")
    ap.add_argument("client", nargs="?", default="larkhall")
    ap.add_argument("--pack", default="pack", help="folder holding the unzipped Keane & Keith pack")
    ap.add_argument("--inbox", default="inbox", help="folder for new files; read on every run")
    ap.add_argument("--out", default="out")
    a = ap.parse_args()
    root = Path(a.pack)
    inbox = sorted(Path(a.inbox).rglob("*")) if Path(a.inbox).exists() else []
    result = close.run(root, a.client, inbox)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{a.client}.json").write_text(json.dumps(result, default=default, indent=1), encoding="utf-8")
    c = result["coverage"]
    print(f"{result['client']}: {result['period']['label']}")
    for f in result["figures"]:
        print(f"  {f['box']:6} {close.money_str(f['amount']):>12}  {f['label']}")
    for ch in result["checks"]:
        print(f"  [{'ok' if ch['ok'] else 'FAIL'}] {ch['name']}: {ch['detail']}")
    print(f"  bank lines {c['bank_lines']}: proved {c['proved']}, asked {c['asked']}, not covered yet {c['not_covered']}")
    print(f"  review queue: {len(result['queue'])}")
    for q in result["queue"]:
        print(f"    - [{q['risk']}] {q['title']} -> ask {q['ask']}")


if __name__ == "__main__":
    main()

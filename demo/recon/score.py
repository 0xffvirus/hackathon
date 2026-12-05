"""Score a run against the planted errors. The only module that reads answer_key.csv."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from recon.store import load_rules, read_results

BANK_TYPES = ("duplicate", "fee", "wrong_name", "date_shift", "bundled", "unprovable")
BOOK_TYPES = ("missing",)
CLAIMED = ("cleared", "proposed")


def _routed(expected: str, status: str, book_ids: list[str], want: list[str], rule_kind: str | None) -> bool:
    """Did the line end where SPEC.md says it should?"""
    if expected in ("unprovable", "duplicate"):
        return status == "ask"
    if expected in ("wrong_name", "date_shift", "bundled"):
        return status == "proposed" and sorted(book_ids) == sorted(want)
    if expected == "fee":
        return status == "ask" or (
            status == "proposed" and rule_kind == "fee" and sorted(book_ids) == sorted(want)
        )
    return False


def score(run_dir: Path) -> dict | None:
    """The tally as a dict, or None when there is no usable answer key."""
    run_dir = Path(run_dir)
    key_path = run_dir / "answer_key.csv"
    if not all((run_dir / n).exists() for n in ("answer_key.csv", "bank.csv", "books.csv")):
        return None
    with open(key_path, newline="", encoding="utf-8") as f:
        key = list(csv.DictReader(f))
    with open(run_dir / "bank.csv", newline="", encoding="utf-8") as f:
        bank_ids = {r["line_id"] for r in csv.DictReader(f)}
    with open(run_dir / "books.csv", newline="", encoding="utf-8") as f:
        book_ids = {r["book_id"] for r in csv.DictReader(f)}
    if {k["id"] for k in key if k["side"] == "bank"} != bank_ids or {
        k["id"] for k in key if k["side"] == "books"
    } != book_ids:
        return None

    results_path = run_dir / "results.csv"
    results = {r.line_id: r for r in read_results(results_path)} if results_path.exists() else {}
    rules = {r.rule_id: r.kind for r in load_rules(run_dir / "rules.json")}
    used_books = {b for r in results.values() if r.status in CLAIMED for b in r.book_ids}

    by_type = {t: {"planted": 0, "caught": 0, "missed": 0, "routed": 0} for t in BANK_TYPES + BOOK_TYPES}
    clean = {"lines": 0, "cleared": 0, "false_alarms": 0}
    missed_ids: list[str] = []
    false_alarm_ids: list[str] = []

    for k in key:
        kid, expected = k["id"], k["expected"]
        want = [b for b in (k.get("expected_book_ids") or "").split(";") if b]
        if k["side"] == "books":
            if expected != "missing":
                continue
            t = by_type["missing"]
            t["planted"] += 1
            if kid in used_books:
                t["missed"] += 1
                missed_ids.append(f"{kid} (missing)")
            else:
                t["caught"] += 1
                t["routed"] += 1
            continue

        r = results.get(kid)
        status = r.status if r else "open"
        if expected == "clean":
            clean["lines"] += 1
            if status == "cleared":
                clean["cleared"] += 1
            else:
                clean["false_alarms"] += 1
                false_alarm_ids.append(f"{kid} ({status})")
            continue
        t = by_type.setdefault(expected, {"planted": 0, "caught": 0, "missed": 0, "routed": 0})
        t["planted"] += 1
        if status == "cleared":
            t["missed"] += 1
            missed_ids.append(f"{kid} ({expected})")
        else:
            t["caught"] += 1
        rule_kind = rules.get(r.rule_id) if r and r.rule_id else None
        if _routed(expected, status, r.book_ids if r else [], want, rule_kind):
            t["routed"] += 1

    planted = sum(t["planted"] for t in by_type.values())
    return {
        "bank_lines": len(bank_ids),
        "book_entries": len(book_ids),
        "errors_planted": planted,
        "caught": sum(t["caught"] for t in by_type.values()),
        "missed": sum(t["missed"] for t in by_type.values()),
        "false_alarms": clean["false_alarms"],
        "routed_correctly": sum(t["routed"] for t in by_type.values()),
        "clean": clean,
        "by_type": by_type,
        "_missed_ids": missed_ids,
        "_false_alarm_ids": false_alarm_ids,
    }


def run(run_dir: Path) -> int:
    run_dir = Path(run_dir)
    s = score(run_dir)
    out = run_dir / "score.json"
    if s is None:
        out.unlink(missing_ok=True)  # never leave a tally from another data set
        print("score: no answer key for this data (not a planted practice set); nothing to score")
        return 0
    missed_ids, false_ids = s.pop("_missed_ids"), s.pop("_false_alarm_ids")
    out.write_text(json.dumps(s, indent=2) + "\n", encoding="utf-8")

    print(
        f"score: caught {s['caught']}/{s['errors_planted']}  missed {s['missed']}  "
        f"false alarms {s['false_alarms']}  routed correctly {s['routed_correctly']}/{s['errors_planted']}"
    )
    print(f"  {'type':<12}{'planted':>8}{'caught':>8}{'missed':>8}{'routed':>8}")
    for name, t in s["by_type"].items():
        print(f"  {name:<12}{t['planted']:>8}{t['caught']:>8}{t['missed']:>8}{t['routed']:>8}")
    c = s["clean"]
    print(f"  {'clean':<12}{c['lines']:>8}  cleared {c['cleared']}, false alarms {c['false_alarms']}")
    if missed_ids:
        print("  missed: " + ", ".join(missed_ids))
    if false_ids:
        print("  false alarms: " + ", ".join(false_ids))
    return 0

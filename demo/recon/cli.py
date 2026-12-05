"""`recon <command>`: one entry point for every step of the demo."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
RUN_STATE = ("results.csv", "asks.json", "agent_log.jsonl", "approvals.csv", "answers.json",
             "rules.json", "score.json", "evidence.html")


def _reset(run_dir: Path, answer_key: bool) -> None:
    """A new data set starts clean: no rules, approvals or answers from the last one."""
    names = RUN_STATE + (("answer_key.csv",) if answer_key else ())
    gone = [n for n in names if (run_dir / n).exists()]
    for n in gone:
        (run_dir / n).unlink()
    if gone:
        print(f"recon: cleared the previous run's {', '.join(gone)}")


def _match_days() -> int:
    try:
        return int(json.loads((ROOT / "config.json").read_text()).get("match_days", 5))
    except (OSError, ValueError):
        return 5


def main(argv: list[str] | None = None) -> int:
    load_dotenv(ROOT / ".env")
    p = argparse.ArgumentParser(prog="recon", description="Prove it or ask: bank reconciliation demo.")
    p.add_argument("--run-dir", type=Path, default=ROOT / "data" / "run", help="where the run's files live (default data/run)")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("plant", help="build a practice set with planted errors and an answer key")
    s.add_argument("--source", type=Path, default=ROOT / "data" / "source" / "dsit-jan-2026.csv")
    s.add_argument("--rows", type=int, default=20)
    s.add_argument("--seed", type=int, default=7)

    sub.add_parser("import", help="convert the organisers' files using config.json")
    sub.add_parser("match", help="exact matches by code")

    s = sub.add_parser("agent", help="resolve open lines with Claude (or --offline)")
    s.add_argument("--offline", action="store_true", help="deterministic policy, no API calls")
    s.add_argument("--workers", type=int, default=4)

    s = sub.add_parser("verify", help="independent re-computation; exit 1 on any mismatch")
    s.add_argument("--final", action="store_true", help="also fail if any line is still open")

    s = sub.add_parser("approve", help="approve proposed matches and voice answers")
    s.add_argument("--approver")
    s.add_argument("--answers-only", action="store_true", help="only the voice answers waiting in n8n")

    s = sub.add_parser("ask", help="write the voice page for the open questions")
    s.add_argument("--line", help="start on this line id")
    s.add_argument("--out", type=Path, default=ROOT / "voice" / "index.html")

    sub.add_parser("score", help="caught / missed / false alarms against the answer key")
    sub.add_parser("report", help="write evidence.html")

    s = sub.add_parser("run", help="match, agent, verify, score, report")
    s.add_argument("--offline", action="store_true")
    s.add_argument("--workers", type=int, default=4)

    a = p.parse_args(argv)
    d: Path = a.run_dir
    d.mkdir(parents=True, exist_ok=True)

    try:
        return _dispatch(a, d)
    except FileNotFoundError as e:
        print(f"recon: {e.filename or e} not found. Run `recon plant` or `recon import` first, or check config.json.")
    except json.JSONDecodeError as e:
        print(f"recon: a JSON file is malformed ({e}). Check config.json and rules.json in {d}.")
    except (ValueError, KeyError) as e:
        print(f"recon: {type(e).__name__}: {e}")
    except (KeyboardInterrupt, EOFError):
        print("\nrecon: stopped")
    return 1


def _dispatch(a: argparse.Namespace, d: Path) -> int:
    from recon import agent, approve, ask, importer, match, plant, report, score, verify
    from recon.store import load_rules

    config = ROOT / "config.json"
    if a.cmd == "plant":
        _reset(d, answer_key=True)
        return plant.run(d, source=a.source, rows=a.rows, seed=a.seed, config_path=config)
    if a.cmd == "import":
        _reset(d, answer_key=True)
        return importer.run(d, config_path=config)
    if a.cmd == "match":
        return match.run(d, config_path=config)
    if a.cmd == "agent":
        return agent.run(d, offline=a.offline, workers=a.workers, match_days=_match_days())
    if a.cmd == "verify":
        return verify.run(d, final=a.final)
    if a.cmd == "approve":
        return approve.run(d, approver=a.approver, answers_only=a.answers_only)
    if a.cmd == "ask":
        return ask.run(d, line=a.line, out=a.out)
    if a.cmd == "score":
        return score.run(d)
    if a.cmd == "report":
        return report.run(d)
    if a.cmd == "run":
        load_rules(d / "rules.json")  # a malformed rules file fails here, before match resets every line
        for step in (
            lambda: match.run(d, config_path=config),
            lambda: agent.run(d, offline=a.offline, workers=a.workers, match_days=_match_days()),
            lambda: verify.run(d, final=True),
            lambda: score.run(d),
            lambda: report.run(d),
        ):
            code = step()
            if code:
                return code
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())

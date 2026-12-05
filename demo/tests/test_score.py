import json

from conftest import read_csv

from recon import score
from recon.store import Rule, read_results, save_rules, write_results


def finish_like_a_perfect_agent(d, fee_rule=False):
    """Route every open line the way SPEC.md says it should end."""
    key = {k["id"]: k for k in read_csv(d / "answer_key.csv")}
    results = read_results(d / "results.csv")
    for r in results:
        if r.status != "open":
            continue
        k = key[r.line_id]
        want = [b for b in k["expected_book_ids"].split(";") if b]
        if k["expected"] in ("wrong_name", "date_shift", "bundled"):
            r.status, r.book_ids = "proposed", want
        elif k["expected"] == "fee" and fee_rule:
            r.status, r.book_ids, r.rule_id = "proposed", want, "R01"
        else:
            r.status = "ask"
    write_results(d / "results.csv", results)
    if fee_rule:
        save_rules(d / "rules.json", [Rule("R01", "fee", "x", 1, "", "test")])
    return key, results


def test_after_match_everything_is_caught_nothing_cleared_wrongly(planted, capsys):
    d = planted()
    assert score.run(d) == 0
    s = json.loads((d / "score.json").read_text())
    assert (s["caught"], s["missed"], s["false_alarms"], s["errors_planted"]) == (7, 0, 0, 7)
    assert s["clean"] == {"lines": 14, "cleared": 14, "false_alarms": 0}
    assert s["routed_correctly"] == 1  # only the missing book is where it should end
    assert set(s["by_type"]) == {"duplicate", "fee", "wrong_name", "date_shift", "bundled", "unprovable", "missing"}
    out = capsys.readouterr().out
    assert "caught 7/7" in out and "false alarms 0" in out


def test_perfect_routing(planted):
    d = planted()
    finish_like_a_perfect_agent(d)
    score.run(d)
    s = json.loads((d / "score.json").read_text())
    assert s["routed_correctly"] == 7
    assert all(t["routed"] == 1 for t in s["by_type"].values())


def test_fee_proposed_with_a_fee_rule_counts_as_routed(planted):
    d = planted()
    finish_like_a_perfect_agent(d, fee_rule=True)
    score.run(d)
    assert json.loads((d / "score.json").read_text())["by_type"]["fee"]["routed"] == 1


def test_wrong_books_are_not_routed(planted):
    d = planted()
    key, results = finish_like_a_perfect_agent(d)
    bundled = next(r for r in results if key[r.line_id]["expected"] == "bundled")
    bundled.book_ids = bundled.book_ids[:1]
    write_results(d / "results.csv", results)
    score.run(d)
    s = json.loads((d / "score.json").read_text())
    assert s["by_type"]["bundled"] == {"planted": 1, "caught": 1, "missed": 0, "routed": 0}


def test_missed_and_false_alarms(planted, capsys):
    d = planted()
    key = {k["id"]: k for k in read_csv(d / "answer_key.csv")}
    results = read_results(d / "results.csv")
    error = next(r for r in results if key[r.line_id]["expected"] == "date_shift")
    error.status, error.book_ids = "cleared", key[error.line_id]["expected_book_ids"].split(";")
    clean = next(r for r in results if key[r.line_id]["expected"] == "clean")
    clean.status, clean.book_ids = "ask", []
    missing = next(k["id"] for k in key.values() if k["expected"] == "missing")
    unprovable = next(r for r in results if key[r.line_id]["expected"] == "unprovable")
    unprovable.status, unprovable.book_ids = "proposed", [missing]
    write_results(d / "results.csv", results)

    score.run(d)
    s = json.loads((d / "score.json").read_text())
    assert (s["caught"], s["missed"], s["false_alarms"]) == (5, 2, 1)
    assert s["by_type"]["date_shift"]["missed"] == 1
    assert s["by_type"]["missing"]["missed"] == 1
    assert s["by_type"]["unprovable"]["caught"] == 1
    out = capsys.readouterr().out
    assert error.line_id in out and clean.line_id in out


def test_no_answer_key_scores_nothing_and_clears_a_stale_tally(planted, capsys):
    d = planted()
    (d / "score.json").write_text("{}")
    (d / "answer_key.csv").unlink()
    assert score.run(d) == 0
    assert not (d / "score.json").exists()
    assert "nothing to score" in capsys.readouterr().out


def test_answer_key_from_another_data_set_is_ignored(planted):
    d = planted()
    bank = (d / "bank.csv").read_text().replace("B001,", "X001,")
    (d / "bank.csv").write_text(bank)
    assert score.run(d) == 0
    assert not (d / "score.json").exists()


def test_score_json_does_not_identify_lines(planted):
    d = planted()
    score.run(d)
    text = (d / "score.json").read_text()
    assert "B0" not in text and "K0" not in text

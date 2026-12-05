from datetime import date

from recon.data import BankLine
from recon.store import Result, Rule, load_rules, read_results, rule_applies, save_rules, write_results


def test_results_round_trip(tmp_path):
    results = [
        Result("B001", "cleared", ["K001"], 0, "", "exact: amount, name, date within 5 days", "match"),
        Result("B002", "proposed", ["K002", "K003"], 0, "", "bundled", "agent"),
        Result("B003", "proposed", ["K004"], 1500, "R01", "fee", "agent"),
        Result("B004", "ask", [], 0, "", "no book entry", "offline"),
    ]
    path = tmp_path / "results.csv"
    write_results(path, results)
    assert read_results(path) == results
    text = path.read_text(encoding="utf-8").splitlines()
    assert text[0] == "line_id,status,book_ids,diff_pence,rule_id,reason,source"
    assert text[2].startswith("B002,proposed,K002;K003,0,")


def test_result_defaults():
    r = Result("B001", "open")
    assert (r.book_ids, r.diff_pence, r.rule_id, r.reason, r.source) == ([], 0, "", "", "")


def test_missing_rules_file_is_empty(tmp_path):
    assert load_rules(tmp_path / "rules.json") == []


def test_rules_round_trip(tmp_path):
    rules = [Rule("R01", "fee", "orion", 1500, "SWIFT fee", "approve")]
    save_rules(tmp_path / "rules.json", rules)
    assert load_rules(tmp_path / "rules.json") == rules


LINE = BankLine("B005", date(2026, 1, 13), "ORION FACILITIES", 2_001_500)


def test_rule_applies_on_text_and_exact_amount():
    rule = Rule("R01", "fee", "Orion Facilities", 1500, "", "")
    assert rule_applies(rule, LINE, 1500)
    assert not rule_applies(rule, LINE, 1501)
    assert not rule_applies(rule, LINE, -1500)


def test_rule_needs_its_text_in_the_description():
    assert not rule_applies(Rule("R02", "fee", "harbour", 1500, "", ""), LINE, 1500)


def test_rule_with_empty_text_or_other_kind_never_applies():
    assert not rule_applies(Rule("R03", "fee", "  ", 1500, "", ""), LINE, 1500)
    assert not rule_applies(Rule("R04", "discount", "orion", 1500, "", ""), LINE, 1500)

from _fixtures import FEE_RULE, make_run

from recon.tools import MAX_QUESTION_CHARS, Ledger


def ledger(tmp_path, rules=None):
    return Ledger.load(make_run(tmp_path, rules))


def test_zero_difference_proposal_is_accepted(tmp_path):
    lg = ledger(tmp_path)
    out = lg.propose_match("B002", ["K002"], "Supplier name abbreviated.")
    assert out["accepted"]
    r = lg.results["B002"]
    assert (r.status, r.book_ids, r.diff_pence, r.source) == ("proposed", ["K002"], 0, "agent")


def test_unexplained_difference_is_rejected(tmp_path):
    lg = ledger(tmp_path)
    out = lg.propose_match("B005", ["K006"], "Looks like the cleaning invoice.")
    assert not out["accepted"] and "£15.00 unexplained" in out["message"]
    assert lg.results["B005"].status == "open"


def test_rule_explains_difference_only_when_it_applies(tmp_path):
    lg = ledger(tmp_path, [FEE_RULE])
    assert not lg.propose_match("B002", ["K007"], "x", "R01")["accepted"]  # wrong line, wrong amount
    assert lg.propose_match("B005", ["K006"], "SWIFT fee.", "R01")["accepted"]
    assert lg.results["B005"].rule_id == "R01" and lg.results["B005"].diff_pence == 1_500


def test_rule_id_dropped_when_difference_is_zero(tmp_path):
    lg = ledger(tmp_path, [FEE_RULE])
    assert lg.propose_match("B002", ["K002"], "same", "R01")["accepted"]
    assert lg.results["B002"].rule_id == ""


def test_book_already_matched_is_rejected_as_possible_duplicate(tmp_path):
    lg = ledger(tmp_path)
    out = lg.propose_match("B007", ["K001"], "Acme again.")
    assert not out["accepted"] and "duplicate" in out["message"]


def test_bad_inputs_are_rejected(tmp_path):
    lg = ledger(tmp_path)
    assert not lg.propose_match("B002", [], "x")["accepted"]
    assert not lg.propose_match("B002", ["K002", "K002"], "x")["accepted"]
    assert not lg.propose_match("B002", ["K999"], "x")["accepted"]
    assert not lg.propose_match("B999", ["K002"], "x")["accepted"]
    assert not lg.propose_match("B001", ["K001"], "x")["accepted"]  # already cleared


def test_second_proposal_on_a_resolved_line_is_rejected(tmp_path):
    lg = ledger(tmp_path)
    assert lg.propose_match("B002", ["K002"], "first")["accepted"]
    assert not lg.propose_match("B002", ["K007"], "second")["accepted"]


def test_ask_person_queues_once_and_limits_length(tmp_path):
    lg = ledger(tmp_path)
    assert not lg.ask_person("B006", "x" * (MAX_QUESTION_CHARS + 1))["queued"]
    assert not lg.ask_person("B006", "   ")["queued"]
    assert lg.ask_person("B006", "What was the Northgate payment for?")["queued"]
    assert not lg.ask_person("B006", "again?")["queued"]
    assert lg.results["B006"].status == "ask"
    assert lg.asks == [{"line_id": "B006", "question": "What was the Northgate payment for?"}]


def test_finalize_turns_every_open_line_into_an_ask(tmp_path):
    lg = ledger(tmp_path)
    lg.propose_match("B002", ["K002"], "x")
    changed = lg.finalize()
    assert set(changed) == {"B003", "B004", "B005", "B006", "B007"}
    assert all(lg.results[i].status == "ask" and lg.results[i].source == "harness" for i in changed)
    assert lg.open_lines() == []


def test_find_candidates_reports_code_computed_differences_and_pairs(tmp_path):
    lg = ledger(tmp_path)
    out = lg.find_candidates("B004")
    assert {"book_ids": ["K004", "K005"]}.items() <= out["pairs_that_sum_exactly"][0].items()
    fee = lg.find_candidates("B005")["candidates"][0]
    assert fee["book_id"] == "K006" and fee["difference_pence"] == 1_500
    assert "K001" not in [c["book_id"] for c in lg.find_candidates("B007")["candidates"]]


def test_compute_diff_lists_rules_and_used_books(tmp_path):
    lg = ledger(tmp_path, [FEE_RULE])
    out = lg.compute_diff("B005", ["K006"])
    assert out["difference_pence"] == 1_500 and out["rules_that_explain_difference"] == ["R01"]
    assert lg.compute_diff("B007", ["K001"])["already_used"] == ["K001"]
    assert "error" in lg.compute_diff("B005", ["K999"])


def test_save_round_trips(tmp_path):
    lg = ledger(tmp_path)
    lg.propose_match("B002", ["K002"], "x")
    lg.ask_person("B006", "What was it for?")
    lg.save(tmp_path)
    again = Ledger.load(tmp_path)
    assert again.results["B002"].status == "proposed"
    assert again.results["B006"].reason == "What was it for?"


def test_long_description_still_becomes_a_question(tmp_path):
    from datetime import date

    from recon.data import BankLine, write_bank
    from recon.store import Result, write_results

    write_bank(tmp_path / "bank.csv", [BankLine("B001", date(2026, 1, 6), "X" * 300, 1_000)])
    from _fixtures import BOOKS
    from recon.data import write_books

    write_books(tmp_path / "books.csv", BOOKS)
    write_results(tmp_path / "results.csv", [Result("B001", "open", [], 0, "", "", "match")])
    lg = Ledger.load(tmp_path)
    assert lg.finalize() == ["B001"]
    assert lg.results["B001"].status == "ask" and len(lg.results["B001"].reason) <= MAX_QUESTION_CHARS


def test_invented_figures_are_refused(tmp_path):
    lg = ledger(tmp_path)
    out = lg.ask_person("B005", "Is the £123.45 difference a bank charge?")
    assert not out["queued"] and "£123.45" in out["message"]
    lg.find_candidates("B005")  # the tools now showed £20,000.00 and the £15.00 difference
    assert lg.ask_person("B005", "We paid Orion £20,015 but the invoice says £20,000. Is that £15 a bank charge?")["queued"]


def test_bank_amount_is_always_allowed_in_a_question(tmp_path):
    lg = ledger(tmp_path)
    assert lg.ask_person("B006", "What was the £4,250 to Northgate for?")["queued"]


def test_invented_figure_in_reason_is_refused(tmp_path):
    lg = ledger(tmp_path)
    out = lg.propose_match("B002", ["K002"], "Matches the £99.99 credit note.")
    assert not out["accepted"] and "£99.99" in out["message"]


def test_a_rejected_proposal_is_refused_on_later_runs(tmp_path):
    from recon.store import Result
    from recon.tools import proposal_signature

    lg = ledger(tmp_path)
    sig = proposal_signature(Result("B002", "proposed", ["K002"], 0, "", "", "agent"))
    lg.decisions = {sig: "reject"}
    out = lg.propose_match("B002", ["K002"], "same again")
    assert not out["accepted"] and "rejected" in out["message"]


def test_spoken_forms():
    from datetime import date

    from recon.tools import spoken_amount, spoken_date, spoken_name

    assert spoken_amount(2_539_300) == "£25,393" and spoken_amount(4_217_460) == "£42,174.60"
    assert spoken_date(date(2026, 1, 1)) == "the 1st of January" and spoken_date(date(2026, 1, 12)) == "the 12th of January"
    assert spoken_date(date(2026, 1, 22)) == "the 22nd of January"
    assert spoken_name("THE GLOBAL STRATEGY NETWORK LTD") == "The Global Strategy Network"
    assert spoken_name("NPL MANAGEMENT LTD") == "NPL Management"

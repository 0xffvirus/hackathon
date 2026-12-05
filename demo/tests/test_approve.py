import json

from _fixtures import make_run

from recon import agent, approve
from recon.store import load_rules, read_results


def scripted(*answers):
    it = iter(answers)
    return lambda prompt: next(it)


def test_approve_and_reject_proposals(tmp_path):
    run_dir = make_run(tmp_path)
    agent.run(run_dir, offline=True)  # proposes B002, B003, B004
    approve.review_proposals(run_dir, "Musa", ask=scripted("a", "r", "s"))
    decisions = {a["line_id"]: a["decision"] for a in approve.read_approvals(run_dir / "approvals.csv")}
    assert decisions == {"B002": "approve", "B003": "reject"}
    r = {x.line_id: x for x in read_results(run_dir / "results.csv")}
    assert r["B002"].status == "proposed"  # approved stays proposed; the approval is in approvals.csv
    assert r["B003"].status == "ask" and r["B003"].reason.startswith("Proposal rejected by Musa")
    assert r["B004"].status == "proposed"  # skipped, still waiting


def test_decided_proposals_are_not_asked_again(tmp_path):
    run_dir = make_run(tmp_path)
    agent.run(run_dir, offline=True)
    approve.review_proposals(run_dir, "Musa", ask=scripted("a", "a", "a"))
    approve.review_proposals(run_dir, "Musa", ask=scripted())  # nothing left: never prompts


def test_voice_answer_approved_in_n8n_and_saved_as_rule(tmp_path, monkeypatch):
    run_dir = make_run(tmp_path)
    calls = []
    monkeypatch.setattr(approve, "fetch_answers", lambda base, secret: [
        {"line_id": "B005", "answer": "That was the SWIFT fee", "conversation_id": "conv_1", "status": "pending", "resume_url": "https://n8n/resume/1"},
        {"line_id": "B006", "answer": "No idea", "conversation_id": "conv_2", "status": "approved", "resume_url": "https://n8n/resume/2"},
    ])
    monkeypatch.setattr(approve, "decide_answer", lambda url, decision, approver, secret="": calls.append((url, decision, approver)) or {})
    assert approve.review_answers(run_dir, "Musa", "https://n8n", "s3cret", ask=scripted("a", "£15")) == 0
    assert calls == [("https://n8n/resume/1", "approve", "Musa")]
    rules = load_rules(run_dir / "rules.json")
    assert len(rules) == 1 and rules[0].amount_pence == 1_500 and rules[0].match_text == "orion facilities"
    kept = json.loads((run_dir / "answers.json").read_text())
    assert kept[0]["answer"] == "That was the SWIFT fee" and kept[0]["decision"] == "approve"

    agent.run(run_dir, offline=True)  # the rule now clears the fee line
    r = {x.line_id: x for x in read_results(run_dir / "results.csv")}
    assert (r["B005"].status, r["B005"].rule_id) == ("proposed", "R01")


def test_unreachable_n8n_is_reported_not_raised(tmp_path, monkeypatch):
    run_dir = make_run(tmp_path)

    def boom(*a):
        raise OSError("connection refused")

    monkeypatch.setattr(approve, "fetch_answers", boom)
    assert approve.review_answers(run_dir, "Musa", "https://n8n", "s", ask=scripted()) == 1


def test_failed_decision_records_nothing(tmp_path, monkeypatch):
    run_dir = make_run(tmp_path)
    monkeypatch.setattr(approve, "fetch_answers", lambda b, s: [{"line_id": "B006", "answer": "x", "status": "pending", "resume_url": "https://n8n/resume/9"}])

    def fail(*a, **k):
        raise OSError("timeout")

    monkeypatch.setattr(approve, "decide_answer", fail)
    approve.review_answers(run_dir, "Musa", "https://n8n", "s", ask=scripted("a"))
    assert not (run_dir / "approvals.csv").exists()


def test_decision_retries_once_when_n8n_is_still_resuming(monkeypatch):
    import io
    import urllib.error

    calls = []

    def fake_request(url, secret, body=None, timeout=15):
        calls.append((url, secret, body))
        if len(calls) == 1:
            raise urllib.error.HTTPError(url, 409, "running already", {}, io.BytesIO(b""))
        return {"status": "approved"}

    monkeypatch.setattr(approve, "_request", fake_request)
    monkeypatch.setattr(approve.time, "sleep", lambda s: None)
    assert approve.decide_answer("https://n8n/resume/1", "approve", "Musa", "s3cret") == {"status": "approved"}
    assert len(calls) == 2 and calls[0][1] == "s3cret" and calls[0][2] == {"decision": "approve", "approver": "Musa"}


def test_answers_are_reviewed_oldest_first_with_context(tmp_path, monkeypatch, capsys):
    run_dir = make_run(tmp_path)
    agent.run(run_dir, offline=True)
    monkeypatch.setattr(approve, "fetch_answers", lambda b, s: [
        {"id": 2, "line_id": "B006", "answer": "newer", "status": "pending", "resume_url": "https://n8n/resume/2", "received_at": "2026-12-05T10:02:00"},
        {"id": 1, "line_id": "B005", "answer": "older", "status": "pending", "resume_url": "https://n8n/resume/1", "received_at": "2026-12-05T10:01:00"},
    ])
    seen = []
    monkeypatch.setattr(approve, "decide_answer", lambda url, *a, **k: seen.append(url) or {})
    approve.review_answers(run_dir, "Musa", "https://n8n", "s", ask=scripted("r", "r"))
    assert seen == ["https://n8n/resume/1", "https://n8n/resume/2"]
    out = capsys.readouterr().out
    assert "ORION FACILITIES" in out and "asked:" in out


def test_a_rerun_asks_again_when_the_proposal_changes_and_keeps_rejections(tmp_path):
    from recon.store import Result, write_results

    run_dir = make_run(tmp_path)
    agent.run(run_dir, offline=True)
    approve.review_proposals(run_dir, "Musa", ask=scripted("a", "r", "a"))  # B002 ok, B003 rejected, B004 ok

    # next run: match resets lines to open, the agent proposes again
    results = [x if x.status == "cleared" else Result(x.line_id, "open", [], 0, "", "", "match") for x in read_results(run_dir / "results.csv")]
    write_results(run_dir / "results.csv", results)
    agent.run(run_dir, offline=True)
    r = {x.line_id: x for x in read_results(run_dir / "results.csv")}
    assert r["B003"].status == "ask"  # the rejected match is refused, so the line is asked
    approve.review_proposals(run_dir, "Musa", ask=scripted())  # B002 and B004 unchanged: nothing to ask

    # a different proposal for an approved line must be asked again
    r["B002"] = Result("B002", "proposed", ["K007"], 4_000_000 - 710_000, "", "changed", "agent")
    write_results(run_dir / "results.csv", [r[k] for k in sorted(r)])
    prompts = []
    approve.review_proposals(run_dir, "Musa", ask=lambda p: prompts.append(p) or "s")
    assert len(prompts) == 1


def test_null_answer_and_untrusted_resume_url(tmp_path, monkeypatch, capsys):
    run_dir = make_run(tmp_path)
    monkeypatch.setattr(approve, "fetch_answers", lambda b, s: [
        {"line_id": "B006", "answer": None, "status": "pending", "resume_url": "https://n8n/resume/1"},
        {"line_id": "B005", "answer": "x", "status": "pending", "resume_url": "https://evil.example/steal"},
    ])
    sent = []
    monkeypatch.setattr(approve, "decide_answer", lambda url, *a, **k: sent.append(url) or {})
    approve.review_answers(run_dir, "Musa", "https://n8n", "s", ask=scripted("a", "", "a"))
    assert sent == ["https://n8n/resume/1"]
    assert "not sending the secret" in capsys.readouterr().out
    kept = json.loads((run_dir / "answers.json").read_text())
    assert kept[0]["answer"] == ""


def test_end_of_input_stops_cleanly_and_keeps_what_was_decided(tmp_path, monkeypatch):
    run_dir = make_run(tmp_path)
    monkeypatch.setattr(approve, "fetch_answers", lambda b, s: [
        {"line_id": "B005", "answer": "fee", "status": "pending", "resume_url": "https://n8n/1", "received_at": "1"},
        {"line_id": "B006", "answer": "?", "status": "pending", "resume_url": "https://n8n/2", "received_at": "2"},
    ])
    monkeypatch.setattr(approve, "decide_answer", lambda *a, **k: {})

    answers = iter(["a", "15"])

    def ask(prompt):
        try:
            return next(answers)
        except StopIteration:
            raise EOFError

    assert approve.review_answers(run_dir, "Musa", "https://n8n", "s", ask=ask) == 0
    assert len(json.loads((run_dir / "answers.json").read_text())) == 1
    assert load_rules(run_dir / "rules.json")[0].amount_pence == 1_500

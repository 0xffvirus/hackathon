import json

from _fixtures import FEE_RULE, make_run

from recon import agent
from recon.store import read_results


def statuses(run_dir):
    return {r.line_id: r for r in read_results(run_dir / "results.csv")}


def test_offline_policy_routes_each_kind_of_line(tmp_path):
    run_dir = make_run(tmp_path)
    assert agent.run(run_dir, offline=True) == 0
    r = statuses(run_dir)
    assert r["B001"].status == "cleared"
    assert (r["B002"].status, r["B002"].book_ids) == ("proposed", ["K002"])   # wrong name
    assert (r["B003"].status, r["B003"].book_ids) == ("proposed", ["K003"])   # date shift
    assert (r["B004"].status, r["B004"].book_ids) == ("proposed", ["K004", "K005"])  # bundled
    assert r["B005"].status == "ask" and "bank charge" in r["B005"].reason    # fee, no rule yet
    assert r["B006"].status == "ask"                                          # unprovable
    assert r["B007"].status == "ask"                                          # duplicate
    assert all(r[i].source == "offline" for i in ("B002", "B005", "B006"))
    asks = json.loads((run_dir / "asks.json").read_text())
    assert {a["line_id"] for a in asks} == {"B005", "B006", "B007"}


def test_offline_policy_uses_an_approved_fee_rule(tmp_path):
    run_dir = make_run(tmp_path, [FEE_RULE])
    agent.run(run_dir, offline=True)
    r = statuses(run_dir)["B005"]
    assert (r.status, r.book_ids, r.rule_id, r.diff_pence) == ("proposed", ["K006"], "R01", 1_500)


def test_no_api_key_falls_back_to_offline(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    run_dir = make_run(tmp_path)
    assert agent.run(run_dir) == 0
    assert "offline policy" in capsys.readouterr().out
    assert statuses(run_dir)["B002"].status == "proposed"


def test_agent_log_records_every_tool_call(tmp_path):
    run_dir = make_run(tmp_path)
    agent.run(run_dir, offline=True)
    records = [json.loads(x) for x in (run_dir / "agent_log.jsonl").read_text().splitlines()]
    assert records and all("line_id" in x and "at" in x for x in records)
    assert {x["tool"] for x in records if x["kind"] == "tool"} >= {"find_candidates", "propose_match", "ask_person"}


def test_tools_refuse_other_lines(tmp_path):
    from recon.tools import Ledger

    run_dir = make_run(tmp_path)
    lg = Ledger.load(run_dir)
    log = agent._Log(run_dir / "agent_log.jsonl")
    tools = {t.name: t for t in agent._make_tools(lg, "B002", log)}
    out = json.loads(tools["propose_match"].call({"line_id": "B003", "book_ids": ["K003"], "reason": "x"}))
    assert "B002 only" in out["error"]
    assert lg.results["B003"].status == "open"
    ok = json.loads(tools["propose_match"].call({"line_id": "B002", "book_ids": ["K002"], "reason": "x"}))
    assert ok["accepted"]


def test_a_crash_in_one_line_still_saves_and_asks(tmp_path, monkeypatch):
    run_dir = make_run(tmp_path)
    real = agent.resolve_offline

    def flaky(ledger, line_id, log):
        if line_id == "B003":
            raise RuntimeError("boom")
        real(ledger, line_id, log)

    monkeypatch.setattr(agent, "resolve_offline", flaky)
    assert agent.run(run_dir, offline=True) == 0
    r = statuses(run_dir)
    assert r["B003"].status == "ask" and r["B003"].source == "harness"
    assert all(x.status != "open" for x in r.values())


class _FakeClient:
    """Stands in for anthropic.Anthropic: every request fails the way the API would."""

    def __init__(self, error):
        self.error = error

        class _Messages:
            def tool_runner(inner, **kwargs):
                raise error

        class _Beta:
            messages = _Messages()

        self.beta = _Beta()


def test_api_errors_switch_to_the_offline_policy(tmp_path, monkeypatch, capsys):
    import anthropic

    run_dir = make_run(tmp_path)
    error = anthropic.BadRequestError.__new__(anthropic.BadRequestError)  # no HTTP objects needed to raise it
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setattr(anthropic, "Anthropic", lambda **kw: _FakeClient(error))
    assert agent.run(run_dir, workers=2) == 0
    out = capsys.readouterr().out
    assert out.count("switching to the offline policy") == 1
    r = statuses(run_dir)
    assert (r["B002"].status, r["B002"].source) == ("proposed", "offline")
    assert all(x.status != "open" for x in r.values())

import json

from recon import cli


def test_plant_resets_the_previous_runs_state(tmp_path, capsys):
    d = tmp_path / "run"
    d.mkdir()
    (d / "rules.json").write_text('[{"rule_id":"R01","kind":"fee","match_text":"acme","amount_pence":1500,"note":"","source":""}]')
    (d / "approvals.csv").write_text("line_id,signature,decision,approver,at\n")
    assert cli.main(["--run-dir", str(d), "plant"]) == 0
    assert not (d / "rules.json").exists() and not (d / "approvals.csv").exists()
    assert "cleared the previous run" in capsys.readouterr().out


def test_full_offline_run_leaves_nothing_open(tmp_path):
    d = tmp_path / "run"
    assert cli.main(["--run-dir", str(d), "plant"]) == 0
    assert cli.main(["--run-dir", str(d), "run", "--offline"]) == 0
    assert cli.main(["--run-dir", str(d), "verify", "--final"]) == 0
    score = json.loads((d / "score.json").read_text())
    assert (d / "evidence.html").exists() and score


def test_commands_on_an_empty_run_dir_print_a_message(tmp_path, capsys):
    d = tmp_path / "empty"
    for cmd in (["match"], ["agent", "--offline"], ["ask", "--out", str(tmp_path / "p.html")]):
        assert cli.main(["--run-dir", str(d), *cmd]) == 1
    out = capsys.readouterr().out
    assert "Run `recon plant` or `recon import` first" in out


def test_malformed_rules_stop_run_before_matching(tmp_path, capsys):
    d = tmp_path / "run"
    cli.main(["--run-dir", str(d), "plant"])
    cli.main(["--run-dir", str(d), "match"])
    before = (d / "results.csv").read_text()
    (d / "rules.json").write_text("{not json")
    assert cli.main(["--run-dir", str(d), "run", "--offline"]) == 1
    assert (d / "results.csv").read_text() == before
    assert "malformed" in capsys.readouterr().out or "recon:" in capsys.readouterr().out

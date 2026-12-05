import json
import re

from _fixtures import make_run

from recon import agent, ask


def test_page_lists_every_ask_and_escapes_text(tmp_path):
    run_dir = make_run(tmp_path)
    agent.run(run_dir, offline=True)
    out = tmp_path / "voice" / "index.html"
    assert ask.run(run_dir, out=out, agent_id="agent_x") == 0
    page = out.read_text()
    assert page.count("<li>") == 3
    assert '"agent_x"' in page
    data = json.loads(re.search(r'<script type="application/json" id="asks">(.*?)</script>', page, re.S).group(1))
    assert [a["line_id"] for a in data] == ["B005", "B006", "B007"]


def test_script_breakout_is_neutralised():
    page = ask.build_page([{"line_id": "B1", "question": "</script><script>alert(1)</script>"}], "agent_x")
    json_block = re.search(r'id="asks">(.*?)</script>', page, re.S).group(1)
    assert json.loads(json_block)[0]["question"] == "</script><script>alert(1)</script>"  # the whole value stayed inside
    assert "<script>alert(1)" not in page
    assert "&lt;/script&gt;" in page


def test_unknown_line_is_an_error(tmp_path):
    run_dir = make_run(tmp_path)
    agent.run(run_dir, offline=True)
    assert ask.run(run_dir, line="B001", out=tmp_path / "p.html") == 1


def test_empty_page_when_nothing_to_ask(tmp_path):
    run_dir = make_run(tmp_path)
    page_path = tmp_path / "p.html"
    ask.run(run_dir, out=page_path)
    assert "No open questions" in page_path.read_text()


def test_page_is_self_contained_apart_from_the_widget(tmp_path):
    page = ask.build_page([{"line_id": "B1", "question": "q", "date": "2026-01-05", "description": "D", "amount": "£1.00"}], "agent_x")
    assert "<link" not in page and "data:font/woff2;base64," in page
    assert re.findall(r'https?://[^\s"\')<]+', page) == [ask.WIDGET_SRC]  # the widget script is the only URL
    assert "Wafy has one question" in page and "5 Jan 2026" in page and "£1.00" in page


def test_widget_gets_only_line_and_question(tmp_path):
    page = ask.build_page([{"line_id": "B1", "question": "q"}], "agent_x")
    assert "w.setAttribute('agent-id', agentId);" in page
    assert "JSON.stringify({ line_id: asks[i].line_id, question: asks[i].question })" in page
    assert f'<script src="{ask.WIDGET_SRC}" async type="text/javascript"></script>' in page


def test_fixed_test_page(tmp_path):
    out = ask.write_test_page(tmp_path / "test.html")
    page = out.read_text(encoding="utf-8")
    assert f'"{ask.DEFAULT_AGENT_ID}"' in page and "B003" in page and "No open questions" not in page

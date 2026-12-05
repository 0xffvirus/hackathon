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
    others = re.search(r'<section class="others".*?</section>', page, re.S).group(0)
    assert others.count("<li>") == 3
    assert '"agent_x"' in page
    data = json.loads(re.search(r'<script type="application/json" id="asks">(.*?)</script>', page, re.S).group(1))
    assert [a["line_id"] for a in data] == ["B005", "B006", "B007"]


def test_script_breakout_is_neutralised():
    page = ask.build_page([{"line_id": "B1", "question": "</script><script>alert(1)</script>"}], "agent_x")
    json_block = re.search(r'id="asks">(.*?)</script>', page, re.S).group(1)
    assert json.loads(json_block)[0]["question"] == "</script><script>alert(1)</script>"  # the whole value stayed inside
    assert "<script>alert(1)" not in page
    assert "&lt;/script&gt;" in page


def test_config_breakout_is_neutralised():
    bad = "</script><script>alert(1)</script><!--"
    page = ask.build_page([{"line_id": "B1", "question": "q %%CONSOLE_JS%%"}], bad)
    cfg = json.loads(re.search(r'id="cfg">(.*?)</script>', page, re.S).group(1))
    assert cfg["agentId"] == bad and cfg["sdk"] == ask.SDK_SRC and cfg["widget"] == ask.WIDGET_SRC
    assert "<script>alert(1)" not in page and "<!--" not in page
    asks = json.loads(re.search(r'id="asks">(.*?)</script>', page, re.S).group(1))
    assert asks[0]["question"] == "q %%CONSOLE_JS%%"  # a placeholder inside data is never filled
    assert page.count("function vars(") == 1


def test_unknown_line_is_an_error(tmp_path):
    run_dir = make_run(tmp_path)
    agent.run(run_dir, offline=True)
    assert ask.run(run_dir, line="B001", out=tmp_path / "p.html") == 1


def test_empty_page_when_nothing_to_ask(tmp_path):
    run_dir = make_run(tmp_path)
    page_path = tmp_path / "p.html"
    ask.run(run_dir, out=page_path)
    assert "No open questions" in page_path.read_text()


ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
SVG_NS = "http://www.w3.org/2000/svg"  # a namespace name inside the presence element, never fetched


def _page():
    return ask.build_page([{"line_id": "B1", "question": "q", "date": "2026-01-05", "description": "D", "amount": "£1.00"}], "agent_x")


def test_page_is_self_contained_apart_from_the_pinned_scripts():
    page = _page()
    assert "<link" not in page and "data:font/woff2;base64," in page
    # no static external script: both are injected by the console, the SDK with its integrity hash
    tags = re.sub(r"(<script[^>]*>).*?</script>", r"\1</script>", page, flags=re.S)  # tags only, not script text
    assert re.findall(r"<script[^>]*>", tags) == [
        '<script type="application/json" id="asks">', '<script type="application/json" id="cfg">',
        "<script>", "<script>", "<script>"]  # presence, stage, console: all inline
    urls = set(re.findall(r'https?://[^\s"\')<`]+', page)) - {SVG_NS}
    assert urls == {ask.SDK_SRC, ask.WIDGET_SRC}
    assert re.fullmatch(r"https://cdn\.jsdelivr\.net/npm/@elevenlabs/client@\d+\.\d+\.\d+/dist/lib\.iife\.js", ask.SDK_SRC)
    assert re.fullmatch(r"https://unpkg\.com/@elevenlabs/convai-widget-embed@\d+\.\d+\.\d+", ask.WIDGET_SRC)
    assert ask.SDK_INTEGRITY.startswith("sha384-") and ask.SDK_INTEGRITY in page
    assert "s.integrity = CFG.sdkIntegrity;" in page and "s.crossOrigin = 'anonymous';" in page
    assert "Wafy has one question" in page and "5 Jan 2026" in page and "£1.00" in page


def test_agent_gets_exactly_line_question_and_channel():
    page = _page()
    # one place builds what the agent is told, with exactly three keys
    assert page.count("function vars(") == 1
    assert ("function vars(i, channel) { return { line_id: asks[i].line_id, question: asks[i].question, "
            "channel: channel }; }") in page
    # the SDK session and the widget fallback both take it from there, and nothing else is passed
    assert page.count("dynamicVariables:") == 1 and "dynamicVariables: vars(current, kind)," in page
    assert page.count("dynamic-variables") == 1
    assert "w.setAttribute('dynamic-variables', JSON.stringify(vars(current, 'call')));" in page
    assert "w.setAttribute('agent-id', CFG.agentId);" in page
    # channel is "call" for voice and "chat" for text; text sessions are textOnly
    assert "start('call')" in page and "start('chat')" in page and "textOnly: kind === 'chat'," in page
    assert "overrides" not in page  # no prompt or voice overrides sent from the page


def test_tabs_are_accessible():
    page = _page()
    assert re.search(r'<div class="tabs" id="tabs" role="tablist" aria-label="[^"]+"', page)
    tabs = re.findall(r'<button class="tab" type="button" role="tab" id="(tab-\w+)" data-tab="\w+" '
                      r'aria-controls="(panel-\w+)" aria-selected="(true|false)" tabindex="(0|-1)">', page)
    assert tabs == [("tab-voice", "panel-voice", "true", "0"), ("tab-text", "panel-text", "false", "-1")]
    for tab, panel, _, _ in tabs:
        assert re.search(rf'role="tabpanel" id="{panel}" aria-labelledby="{tab}" tabindex="0"', page)
    assert 'id="panel-text" aria-labelledby="tab-text" tabindex="0" hidden>' in page
    for key in ("'ArrowRight'", "'ArrowLeft'", "'Home'", "'End'"):
        assert key in page  # arrow keys, Home and End move between tabs
    assert "t.tabIndex = on ? 0 : -1;" in page  # roving tabindex
    assert 'role="log" aria-live="polite"' in page  # the chat thread is announced
    assert 'aria-label="Send"' in page and 'aria-label="Mute microphone"' in page


def test_trust_and_approval_copy_is_on_the_page():
    page = _page()
    assert "Wafy is an AI assistant. It asks; it never guesses." in page
    assert "Sent to finance for approval." in page and "Nothing is recorded until a person approves it." in page
    assert "r.tool_name !== 'submit_answer'" in page  # only the submit tool marks an answer as sent


def test_nav_has_no_arabic():
    page = _page()
    nav = re.search(r'<header class="topbar">.*?</header>', page, re.S).group(0)
    assert "Wafy" in nav and not ARABIC.search(nav)


def test_text_reaches_the_page_as_text_only():
    page = _page()
    script = page[page.index("const $ = (id) =>"):]
    assert "innerHTML" not in script and "insertAdjacentHTML" not in script and "document.write" not in script
    assert ".textContent = " in script


def test_fixed_test_page(tmp_path):
    out = ask.write_test_page(tmp_path / "test.html")
    page = out.read_text(encoding="utf-8")
    assert f'"{ask.DEFAULT_AGENT_ID}"' in page and "B003" in page and "No open questions" not in page
    assert 'role="tablist"' in page and "Answer Wafy" in page


# ---- the live stage: the book shown next to an ask, and the page wiring

from datetime import date as _date

from recon.data import BankLine, BookEntry, write_bank, write_books
from recon.store import Result, write_results


def _stage_run(tmp_path, books, bank, results):
    write_books(tmp_path / "books.csv", books)
    write_bank(tmp_path / "bank.csv", bank)
    write_results(tmp_path / "results.csv", results)
    return ask.collect_asks(tmp_path)


def test_ask_gets_the_closest_book_and_the_gap(tmp_path):
    asks = _stage_run(
        tmp_path,
        [BookEntry("K1", _date(2026, 1, 5), "Npl Management Ltd", 4_216_710, ""),
         BookEntry("K2", _date(2026, 1, 5), "Northgate Ltd", 4_217_460, "")],  # exact amount, other name
        [BankLine("B1", _date(2026, 1, 5), "NPL MANAGEMENT LTD", 4_217_460)],
        [Result("B1", "ask", [], 0, "", "Is that £7.50 a bank charge?", "agent")],
    )
    assert asks[0]["book"] == {"date": "5 Jan 2026", "payee": "Npl Management Ltd", "amount": "£42,167.10"}
    assert asks[0]["difference"] == "£7.50"
    assert asks[0]["question"] == "Is that £7.50 a bank charge?"


def test_no_book_when_used_far_or_unlike(tmp_path):
    asks = _stage_run(
        tmp_path,
        [BookEntry("K1", _date(2026, 1, 20), "Global Strategy Network Ltd", 2_960_000, ""),  # used by B9
         BookEntry("K2", _date(2026, 1, 28), "Ashcombe Digital", 2_539_300 - 5_001, ""),        # just over £50 away
         BookEntry("K3", _date(2026, 1, 28), "Orion Facilities", 2_539_300, "")],              # same amount, unlike name
        [BankLine("B1", _date(2026, 1, 20), "THE GLOBAL STRATEGY NETWORK LTD", 2_960_000),
         BankLine("B2", _date(2026, 1, 28), "ASHCOMBE DIGITAL", 2_539_300),
         BankLine("B9", _date(2026, 1, 20), "THE GLOBAL STRATEGY NETWORK LTD", 2_960_000)],
        [Result("B1", "ask", [], 0, "", "q1", "agent"), Result("B2", "ask", [], 0, "", "q2", "agent"),
         Result("B9", "cleared", ["K1"], 0, "", "exact", "match")],
    )
    assert [(a["line_id"], a["book"], a["difference"]) for a in asks] == [("B1", None, None), ("B2", None, None)]


def test_closest_book_prefers_the_name_then_the_smallest_gap():
    line = BankLine("B1", _date(2026, 1, 9), "ORION FACILITIES LTD", 201_500)
    books = [BookEntry("K1", _date(2026, 1, 5), "Orion Facilities", 200_000, ""),
             BookEntry("K2", _date(2026, 1, 9), "Orion Facilities Ltd", 201_000, ""),
             BookEntry("K3", _date(2026, 1, 9), "Orion Facility Services", 201_500, "")]
    assert ask.closest_book(line, books, set()).book_id == "K2"  # same name as K1 once normalised, smaller gap
    assert ask.closest_book(line, books, {"K1", "K2"}).book_id == "K3"
    assert ask.closest_book(line, books, {"K1", "K2", "K3"}) is None


def test_page_carries_ledger_data_but_the_agent_does_not(tmp_path):
    a = {"line_id": "B1", "question": "q", "date": "2026-01-05", "description": "NPL", "amount": "£42,174.60",
         "book": {"date": "5 Jan 2026", "payee": "Npl", "amount": "£42,167.10"}, "difference": "£7.50"}
    page = ask.build_page([a], "agent_x")
    data = json.loads(re.search(r'id="asks">(.*?)</script>', page, re.S).group(1))
    assert data[0]["ledger"] == {"bank": {"date": "5 Jan 2026", "payee": "NPL", "amount": "£42,174.60"},
                                 "book": a["book"], "difference": "£7.50"}
    assert "function ledgerData() { return asks[current].ledger; }" in page
    # the agent still gets exactly line_id, question and channel
    assert page.count("dynamicVariables:") == 1 and "dynamicVariables: vars(current, kind)," in page


def test_client_tools_and_stage_are_wired():
    page = _page()
    assert "clientTools: {" in page
    assert "show_note: (p) => { if (mine()) clientTools.show_note(p); }," in page
    assert "show_explainer: (p) => { if (mine()) clientTools.show_explainer(p); }," in page
    assert "const TOPICS = ['why_asking', 'bank_vs_books', 'bank_charge', 'approval', 'rule'];" in page
    assert "TOPICS.indexOf(topic) < 0) return;" in page  # unknown topics are ignored
    for tag in ('<wafy-ledger id="ledger" hidden></wafy-ledger>', '<wafy-explainer id="explainer" hidden></wafy-explainer>',
                '<wafy-notes id="notes"></wafy-notes>', '<wafy-journey id="journey" step="asked"></wafy-journey>'):
        assert tag in page
    # deterministic triggers: connect, messages, the submit tool
    assert "stageStart(my)" in page and "stageHears(" in page and "stageSending();" in page and "stageSent();" in page
    if (ask.Path(ask.assets.__file__).parent / "wafy-stage.js").exists():
        assert 'customElements.define("wafy-ledger"' in page or "customElements.define('wafy-ledger'" in page


def test_hold_to_talk_for_noisy_rooms():
    page = _page()
    # a switch with its state, a press-and-hold button, and a description of what it does
    assert re.search(r'<button class="ptt" type="button" id="v-ptt" aria-pressed="false" aria-describedby="v-ptt-hint">', page)
    assert "Noisy room · hold to talk" in page and 'id="v-ptt-hint"' in page
    assert '<button class="btn btn--ask talk" type="button" id="v-talk" aria-pressed="false"' in page
    assert ".talk { min-inline-size: 15rem; touch-action: none;" in page  # no long-press menu or scroll on touch
    # ?ptt=1 forces it on (?ptt=0 off), else the last choice on this device, read and written safely
    assert "new URLSearchParams(location.search).get('ptt')" in page
    assert "try { return localStorage.getItem('wafy.ptt') === '1'; } catch (e) { return false; }" in page
    assert "try { localStorage.setItem('wafy.ptt'" in page
    # the mic: one place decides, shut unless held; Space works outside text fields without scrolling
    assert "function micOpen() { return S.ptt ? S.holding : !S.muted; }" in page
    assert "S.conv.setMicMuted(!micOpen());" in page
    for ev in ("'pointerdown'", "'pointerup'", "'pointercancel'", "'lostpointercapture'", "'pointerleave'", "'contextmenu'"):
        assert ev in page
    assert "e.code !== 'Space' || typing(e.target)" in page and "e.preventDefault();  // no page scroll" in page
    assert "Muted until you hold to talk" in page and "Talking… release to send" in page
    # still exactly the three dynamic variables
    assert page.count("dynamicVariables:") == 1 and "dynamicVariables: vars(current, kind)," in page

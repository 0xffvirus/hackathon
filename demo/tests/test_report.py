import re
from datetime import date

from recon import report, score
from recon.data import BankLine, BookEntry, write_bank, write_books
from recon.store import Result, Rule, save_rules, write_results


def test_report_after_a_scored_run(planted):
    d = planted()
    score.run(d)
    assert report.run(d) == 0
    html = (d / "evidence.html").read_text(encoding="utf-8")
    assert html.startswith("<!doctype html>")
    body = html[html.index("<body>"):]
    # Wafy header, then the hero (title and tally), then the line table
    assert body.index('class="topbar"') < body.index("<h1>") < body.index('class="tally"') < body.index("<table>")
    assert ">7/7<" in body and "False alarms" in body and "Caught" in body
    assert "Prove it or ask" in body
    nav = body[body.index('<header class="topbar">'):body.index("</header>")]
    assert "Wafy" in nav and not re.search(r"[\u0600-\u06FF\uFB50-\uFDFF\uFE70-\uFEFF]", nav)  # English-only nav
    assert "Bank lines (20)" in body
    assert body.count('class="badge b-proved">proved<') == 14  # "cleared" in the data, "proved" on screen
    assert "Unmatched book entries (6)" in body  # books behind the 5 open book-backed lines + the missing one
    assert "£" in body


def test_report_is_self_contained_and_escaped(tmp_path):
    write_books(tmp_path / "books.csv", [
        BookEntry("K1", date(2026, 1, 5), "Orion <b>Facilities</b>", 200_000, "a & b"),
        BookEntry("K2", date(2026, 1, 6), "Unused & Co", 5_000, "<i>ref</i>"),
    ])
    write_bank(tmp_path / "bank.csv", [
        BankLine("B1", date(2026, 1, 9), "<script>alert(1)</script>", 201_500),
        BankLine("B2", date(2026, 1, 9), "NORTHGATE", 42_500),
    ])
    write_results(tmp_path / "results.csv", [
        Result("B1", "proposed", ["K1"], 1_500, "R01", 'fee "quoted" <reason>', "agent"),
        Result("B2", "ask", [], 0, "", "no book entry", "agent"),
    ])
    save_rules(tmp_path / "rules.json", [Rule("R01", "fee", "<orion>", 1_500, "", "approve")])
    report.run(tmp_path)
    html = (tmp_path / "evidence.html").read_text(encoding="utf-8")

    assert "<script>" not in html and "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "<b>Facilities</b>" not in html and "Orion &lt;b&gt;Facilities&lt;/b&gt;" in html
    assert "&lt;i&gt;ref&lt;/i&gt;" in html and "&lt;reason&gt;" in html and "&lt;orion&gt;" in html
    assert "http://" not in html and "https://" not in html and "<link" not in html
    assert "@font-face" in html and "data:font/woff2;base64," in html and 'url("fonts/' not in html  # fonts inlined
    assert "Wafy" in html
    assert "£2,015.00" in html and "£15.00" in html  # amount and difference
    assert 'class="badge b-proposed">proposed<' in html and 'class="badge b-ask">ask<' in html
    assert "Unused &amp; Co" in html  # K2 listed as unmatched
    assert 'class="tally"' not in html  # no score.json, no tally


def test_report_without_results_shows_lines_as_open(tmp_path):
    write_books(tmp_path / "books.csv", [BookEntry("K1", date(2026, 1, 5), "Acme", 100, "")])
    write_bank(tmp_path / "bank.csv", [BankLine("B1", date(2026, 1, 5), "ACME", 100)])
    report.run(tmp_path)
    html = (tmp_path / "evidence.html").read_text(encoding="utf-8")
    assert "no result yet" in html and 'b-open">open<' in html

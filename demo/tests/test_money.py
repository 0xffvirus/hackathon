import re

import pytest

from recon.money import fmt, parse_amount

POUND = "£145,000,000.00"


@pytest.mark.parametrize(
    "text, pence",
    [
        ("£1,234.56", 123456),
        ("-12.30", -1230),
        ("(12.30)", -1230),
        ("(£12.30)", -1230),
        ("-£12.30", -1230),
        ("£-12.30", -1230),
        ("12.30-", -1230),
        ("1234", 123400),
        (" 1,000 ", 100000),
        ("GBP 5", 500),
        ("gbp 5.5", 550),
        ("£ 1,234,567.8", 123456780),
        ("\u221212.30", -1230),  # Unicode minus
        ("\u201312.30", -1230),  # en dash
        ("£\u221212.30", -1230),
        ("0", 0),
        ("0.01", 1),
        (POUND, 14_500_000_000),
        ("�145,000,000.00", 14_500_000_000),
        ("Â£145,000,000.00", 14_500_000_000),
        ("\xa0£26,850.00\xa0", 2_685_000),
    ],
)
def test_parse_amount(text, pence):
    assert parse_amount(text) == pence


def test_exact_pence_without_float_error():
    assert parse_amount("(2.67)") == -267
    assert parse_amount("0.29") == 29  # float(0.29) * 100 == 28.999999999999996


@pytest.mark.parametrize("text", ["£1,234.567", "12.345", "0.005"])
def test_more_than_two_decimal_places_is_rejected(text):
    with pytest.raises(ValueError, match=re.escape(repr(text))):
        parse_amount(text)


def test_huge_number_is_a_value_error():
    with pytest.raises(ValueError, match="too large"):
        parse_amount("1" * 29)
    with pytest.raises(ValueError):
        parse_amount("9" * 40 + ".99")


def test_pound_sign_survives_every_decoding_of_the_latin1_file():
    raw = POUND.encode("latin-1")
    assert parse_amount(raw.decode("latin-1")) == 14_500_000_000
    assert parse_amount(raw.decode("utf-8", errors="replace")) == 14_500_000_000  # "�145..."
    assert parse_amount(POUND.encode("utf-8").decode("latin-1")) == 14_500_000_000  # "Â£145..."


@pytest.mark.parametrize(
    "bad",
    [
        "", "   ", "abc", "£", "N/A", "12.34.56", "1,2a", "--5", "12 34", "(12.30", "12.30)", "Total 5", "1e5",
        # malformed thousands groups
        "12,34", "1,5", ",5", "5,,,", "1,2345", "12,345,67", "1234,567",
        # other currencies
        "$12.30", "€12.30", "USD 12.30", "££12.30",
        # double negatives
        "-(12.30)", "-12.30-", "(12.30)-", "\u2212(12.30)",
        # no digits on one side of the point
        ".5", "12.",
    ],
)
def test_garbage_raises(bad):
    with pytest.raises(ValueError):
        parse_amount(bad)


def test_non_text_raises():
    with pytest.raises(ValueError):
        parse_amount(12.3)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "pence, text",
    [(123456, "£1,234.56"), (0, "£0.00"), (5, "£0.05"), (-1230, "-£12.30"), (14_500_000_000, "£145,000,000.00")],
)
def test_fmt(pence, text):
    assert fmt(pence) == text


@pytest.mark.parametrize("pence", [0, 1, 99, 100, 123456, -1230, 14_500_000_000])
def test_fmt_round_trips(pence):
    assert parse_amount(fmt(pence)) == pence

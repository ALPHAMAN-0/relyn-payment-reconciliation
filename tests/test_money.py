from dataclasses import replace
from decimal import Decimal

import pytest

from recon.config import DEFAULT_SETTINGS as S
from recon.config import FeeRule
from recon.money import contract_fee, fmt, to_major, to_minor


@pytest.mark.parametrize(
    ("text", "currency", "minor"),
    [
        ("59.50", "GBP", 5950),
        ("3,118.65", "EUR", 311865),  # bank export: thousands separator
        ("2,892", "JPY", 2892),  # bank export: JPY has no minor unit
        ("3000.00", "JPY", 3000),  # orders export writes JPY with .00
        (" 19.00 ", "EUR", 1900),
        ("0.00", "USD", 0),
        ("-150.00", "EUR", -15000),
    ],
)
def test_to_minor_parses_export_formats(text, currency, minor):
    assert to_minor(text, currency, S) == minor


@pytest.mark.parametrize(
    ("text", "currency"),
    [
        ("3000.50", "JPY"),  # half a yen does not exist
        ("12.345", "EUR"),  # sub-cent amount
        ("abc", "EUR"),
        ("", "EUR"),
        ("NaN", "EUR"),
    ],
)
def test_to_minor_rejects_impossible_amounts(text, currency):
    with pytest.raises(ValueError):
        to_minor(text, currency, S)


def test_to_minor_rejects_unknown_currency():
    with pytest.raises(ValueError, match="CHF"):
        to_minor("1.00", "CHF", S)


@pytest.mark.parametrize(
    ("minor", "currency", "text"),
    [
        (311865, "EUR", "EUR 3,118.65"),
        (2892, "JPY", "JPY 2,892"),
        (-15000, "EUR", "EUR -150.00"),
        (0, "USD", "USD 0.00"),
    ],
)
def test_fmt_is_for_people(minor, currency, text):
    assert fmt(minor, currency, S) == text


@pytest.mark.parametrize(
    ("minor", "currency", "text"),
    [(5950, "GBP", "59.50"), (2892, "JPY", "2892"), (-15000, "EUR", "-150.00")],
)
def test_to_major_is_exact_and_machine_readable(minor, currency, text):
    assert to_major(minor, currency, S) == text


@pytest.mark.parametrize(
    ("amount", "currency", "fee"),
    [
        (14900, "EUR", 249),  # 223.5 + 25 = 248.5 -> 249 (half-even would give 248)
        (9900, "EUR", 174),  # 148.5 + 25 = 173.5 -> 174
        (7900, "GBP", 139),  # 118.5 + 20 = 138.5 -> 139
        (29400, "USD", 883),  # 852.6 + 30 = 882.6 -> 883
        (29800, "JPY", 1073),  # 1072.8 -> 1073
        (5000, "JPY", 180),  # exact
        (8500, "EUR", 153),  # ORD-100152 was charged in EUR: this is its correct fee
        (8500, "GBP", 148),  # using the order's GBP would wrongly expect this
    ],
)
def test_contract_fee_rounds_half_up_to_the_minor_unit(amount, currency, fee):
    assert contract_fee(amount, currency, S) == fee


def test_contract_fee_follows_the_settings():
    cheaper_gbp = replace(
        S, fees={**S.fees, "GBP": FeeRule(percent=Decimal("1.4"), fixed=Decimal("0.20"))}
    )
    assert contract_fee(10000, "GBP", cheaper_gbp) == 160


def test_contract_fee_rejects_currency_without_a_contract():
    with pytest.raises(ValueError, match="CHF"):
        contract_fee(1000, "CHF", S)

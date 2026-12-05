"""Business rules that are likely to change: fee contract, currencies, payout timing, time zones.

A requirement change should start here. Everything else receives a `Settings` object,
so tests can run the same code under different rules.
"""

from dataclasses import dataclass, field
from datetime import UTC, tzinfo
from decimal import Decimal
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class FeeRule:
    """Contracted processing fee: `percent` % of the charge plus `fixed` (in major units)."""

    percent: Decimal
    fixed: Decimal


DUBLIN = ZoneInfo("Europe/Dublin")

# Digits after the decimal point: EUR 1.00 = 100 cents; JPY has no minor unit.
EXPONENTS: dict[str, int] = {"EUR": 2, "GBP": 2, "USD": 2, "JPY": 0}

# Charged per successful charge, rounded half-up to the minor unit (brief, "Processing fees").
FEES: dict[str, FeeRule] = {
    "EUR": FeeRule(percent=Decimal("1.5"), fixed=Decimal("0.25")),
    "GBP": FeeRule(percent=Decimal("1.5"), fixed=Decimal("0.20")),
    "USD": FeeRule(percent=Decimal("2.9"), fixed=Decimal("0.30")),
    "JPY": FeeRule(percent=Decimal("3.6"), fixed=Decimal("0")),
}


@dataclass(frozen=True)
class Settings:
    exponents: dict[str, int] = field(default_factory=lambda: dict(EXPONENTS))
    fees: dict[str, FeeRule] = field(default_factory=lambda: dict(FEES))
    # The processor puts activity into one payout per calendar day in this time zone.
    payout_tz: tzinfo = UTC
    # Harbourline's app server and database run on Dublin time, so orders.csv does too.
    books_tz: tzinfo = DUBLIN
    # A payout reaches the bank this many calendar days after its activity day.
    payout_lag_days: int = 2


DEFAULT_SETTINGS = Settings()

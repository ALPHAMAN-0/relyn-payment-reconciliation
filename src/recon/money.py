"""Money is an int of minor units (cents, pence, yen). Floats never touch an amount.

Decimal is used only at the edges: parsing text, applying a percentage, formatting.
"""

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from recon.config import FeeRule, Settings


def exponent(currency: str, s: Settings) -> int:
    try:
        return s.exponents[currency]
    except KeyError:
        raise ValueError(f"unsupported currency: {currency!r}") from None


def to_minor(text: str, currency: str, s: Settings) -> int:
    """'3,118.65' EUR -> 311865, '3000.00' JPY -> 3000.

    Raises ValueError for text that is not a number or has more decimals than the currency has.
    """
    exp = exponent(currency, s)
    try:
        value = Decimal(text.strip().replace(",", ""))
    except InvalidOperation:
        raise ValueError(f"not an amount: {text!r}") from None
    if not value.is_finite():
        raise ValueError(f"not an amount: {text!r}")
    minor = value.scaleb(exp)
    if minor != minor.to_integral_value():
        raise ValueError(f"{text!r} has more decimals than {currency} allows")
    return int(minor)


def to_major(minor: int, currency: str, s: Settings) -> str:
    """311865 EUR -> '3118.65': exact text for JSON, no thousands separator."""
    exp = exponent(currency, s)
    return f"{Decimal(minor).scaleb(-exp):.{exp}f}"


def number(minor: int, currency: str, s: Settings) -> str:
    """311865 EUR -> '3,118.65': for tables that already name the currency."""
    exp = exponent(currency, s)
    return f"{Decimal(minor).scaleb(-exp):,.{exp}f}"


def fmt(minor: int, currency: str, s: Settings) -> str:
    """311865 EUR -> 'EUR 3,118.65': for people."""
    return f"{currency} {number(minor, currency, s)}"


def exact_fee(amount: int, currency: str, s: Settings) -> Decimal:
    """The contracted fee before rounding, in minor units: 8500 EUR -> Decimal('152.5')."""
    try:
        rule = s.fees[currency]
    except KeyError:
        raise ValueError(f"no fee contract for currency: {currency!r}") from None
    return Decimal(amount) * rule.percent / 100 + rule.fixed.scaleb(exponent(currency, s))


def fee_terms(rule: FeeRule, currency: str) -> str:
    """'1.5% + EUR 0.25', or '3.6%' when there is no fixed part."""
    return f"{rule.percent}% + {currency} {rule.fixed}" if rule.fixed else f"{rule.percent}%"


def contract_fee(amount: int, currency: str, s: Settings) -> int:
    """Contracted fee for a successful charge of `amount` minor units, rounded half-up."""
    return int(exact_fee(amount, currency, s).quantize(Decimal(1), rounding=ROUND_HALF_UP))

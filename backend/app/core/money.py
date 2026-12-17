from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Iterable, Union

NumberLike = Union[Decimal, int, float, str, None]
TWO_PLACES = Decimal("0.01")


def to_decimal(value: NumberLike, default: str = "0.00") -> Decimal:
    """Convert numeric values safely to a Decimal without binary float drift."""
    if value is None:
        return Decimal(default)
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return Decimal(default)


def quantize_money(value: NumberLike) -> Decimal:
    """Round a monetary value to 2 decimal places using ROUND_HALF_UP."""
    return to_decimal(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def decimal_sum(values: Iterable[NumberLike]) -> Decimal:
    """Sum monetary values accurately using Decimal arithmetic."""
    total = Decimal("0.00")
    for v in values:
        total += to_decimal(v)
    return quantize_money(total)


def money_to_float(value: NumberLike) -> float:
    """Convert a quantized Decimal to float for JSON API serialization."""
    return float(quantize_money(value))

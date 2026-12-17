"""Exact minor-unit calculations and deterministic residual allocation."""

from decimal import ROUND_HALF_UP, Decimal, localcontext

MAX_MONEY = 10**15


def rate_amount(amount_minor: int, basis_points: int) -> int:
    if type(amount_minor) is not int or not 0 <= amount_minor <= MAX_MONEY:
        raise ValueError("amount must be integer minor units within 0..10^15")
    if type(basis_points) is not int or not 0 <= basis_points <= 10000:
        raise ValueError("basis points must be an integer in 0..10000")
    with localcontext() as context:
        context.prec = 40
        value = Decimal(amount_minor) * Decimal(basis_points) / Decimal(10000)
        return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def allocate_minor(
    amount_minor: int, quantity: int, total_quantity: int, *, offset: int = 0
) -> int:
    """Allocate a consecutive unit range; floor prefixes put residuals on later units."""
    if any(type(v) is not int for v in (amount_minor, quantity, total_quantity, offset)):
        raise ValueError("allocation arguments must be integers")
    if not 0 <= amount_minor <= MAX_MONEY or not 0 <= offset <= offset + quantity <= total_quantity:
        raise ValueError("invalid allocation range")
    if total_quantity <= 0:
        raise ValueError("total quantity must be positive")
    return (
        amount_minor * (offset + quantity) // total_quantity
        - amount_minor * offset // total_quantity
    )

"""Utility functions for the Lume SDK."""

from __future__ import annotations

from decimal import Decimal, ROUND_DOWN

from eth_account import Account


def generate_wallet() -> tuple[str, str]:
    """Generate a new Ethereum private key and address.

    Returns:
        Tuple of (private_key_hex, address). The private key is a raw hex
        string without the ``0x`` prefix.

    Example::

        >>> private_key, address = generate_wallet()
        >>> print(address)
        0xAbC123...
    """
    acct = Account.create()
    return acct.key.hex(), acct.address


def to_atomic(amount: float | int | str | Decimal) -> int:
    """Convert a human-readable amount to atomic units (6 decimals).

    Uses :class:`~decimal.Decimal` internally to avoid floating-point
    rounding errors.

    Args:
        amount: Human-readable value (e.g. ``1.5`` for 1.5 USDC).

    Returns:
        Integer in atomic units (e.g. ``1_500_000``).
    """
    d = Decimal(str(amount))
    d = d.quantize(Decimal("0.000001"), rounding=ROUND_DOWN)
    return int(d * Decimal("1000000"))


def from_atomic(amount: int) -> Decimal:
    """Convert atomic units (6 decimals) to a human-readable :class:`~decimal.Decimal`.

    Args:
        amount: Value in atomic units (e.g. ``1_500_000``).

    Returns:
        Decimal value (e.g. ``Decimal('1.500000')``).
    """
    return Decimal(amount) / Decimal("1000000")

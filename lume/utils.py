"""Utility functions for the Lume SDK."""

from __future__ import annotations

import json
import os
from decimal import Decimal, ROUND_DOWN
from pathlib import Path

from eth_account import Account

DEFAULT_KEYSTORE_DIR: str = os.path.join(str(Path.home()), ".lume")
DEFAULT_KEYSTORE_PATH: str = os.path.join(DEFAULT_KEYSTORE_DIR, "keystore.json")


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


def encrypt_private_key(private_key: str, password: str) -> dict:
    """Encrypt a private key using Ethereum keystore v3 format.

    Args:
        private_key: Hex private key (with or without 0x prefix).
        password: Password to encrypt with.

    Returns:
        Keystore v3 JSON-compatible dict.
    """
    if not private_key.startswith("0x"):
        private_key = "0x" + private_key
    return Account.encrypt(private_key, password)


def decrypt_private_key(keystore: dict, password: str) -> str:
    """Decrypt a private key from an Ethereum keystore v3 dict.

    Args:
        keystore: Keystore v3 dict (as returned by :func:`encrypt_private_key`).
        password: Password used during encryption.

    Returns:
        Hex private key *without* the ``0x`` prefix.

    Raises:
        ValueError: If the password is incorrect.
    """
    try:
        raw = Account.decrypt(keystore, password)
        return raw.hex()
    except Exception as exc:
        raise ValueError("Incorrect password or corrupted keystore") from exc


def save_keystore(keystore: dict, path: str = DEFAULT_KEYSTORE_PATH) -> str:
    """Persist a keystore dict to disk with restrictive permissions.

    Creates the parent directory (mode 0o700) if it does not exist and
    writes the file with mode 0o600 so only the current user can read it.

    Args:
        keystore: Keystore v3 dict.
        path: Destination file path.

    Returns:
        The absolute path where the keystore was saved.
    """
    directory = os.path.dirname(path)
    os.makedirs(directory, mode=0o700, exist_ok=True)
    with open(path, "w") as f:
        json.dump(keystore, f, indent=2)
    os.chmod(path, 0o600)
    return os.path.abspath(path)


def load_keystore(path: str = DEFAULT_KEYSTORE_PATH) -> dict | None:
    """Load a keystore dict from disk.

    Args:
        path: Path to the keystore JSON file.

    Returns:
        The parsed keystore dict, or ``None`` if the file does not exist.
    """
    if not os.path.isfile(path):
        return None
    with open(path) as f:
        return json.load(f)


def keystore_exists(path: str = DEFAULT_KEYSTORE_PATH) -> bool:
    """Check whether a keystore file exists at *path*.

    Args:
        path: Path to check.

    Returns:
        ``True`` if the file exists, ``False`` otherwise.
    """
    return os.path.isfile(path)

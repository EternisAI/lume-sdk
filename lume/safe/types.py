"""Type definitions for Safe wallet operations."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum


class Operation(IntEnum):
    """Safe transaction operation type."""

    CALL = 0
    DELEGATECALL = 1


@dataclass(frozen=True, slots=True)
class SafeCall:
    """A single call to be executed via Safe."""

    target: str
    value: int
    data: bytes
    operation: Operation = Operation.CALL


@dataclass(frozen=True, slots=True)
class SafeTransactionResult:
    """Result of a Safe transaction execution."""

    tx_hash: str
    safe_tx_hash: str
    nonce: int
    executed: bool


@dataclass(frozen=True, slots=True)
class PositionBalances:
    """Balances for YES and NO outcome tokens."""

    yes_balance: int
    no_balance: int
    yes_token_id: int
    no_token_id: int

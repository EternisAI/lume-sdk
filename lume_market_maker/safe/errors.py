"""Custom exceptions for Safe wallet operations."""

from __future__ import annotations


class SafeError(Exception):
    """Base exception for Safe-related errors."""

    pass


class SafeWalletError(SafeError):
    """Error during Safe wallet creation."""

    pass


class SafeExecutionError(SafeError):
    """Error during Safe transaction execution."""

    pass


class InsufficientBalanceError(SafeError):
    """Insufficient token balance for operation."""

    def __init__(self, token: str, required: int, available: int):
        self.token = token
        self.required = required
        self.available = available
        super().__init__(
            f"Insufficient {token} balance: required {required}, available {available}"
        )


class InsufficientAllowanceError(SafeError):
    """Insufficient token allowance for operation."""

    def __init__(self, token: str, spender: str, required: int, allowance: int):
        self.token = token
        self.spender = spender
        self.required = required
        self.allowance = allowance
        super().__init__(
            f"Insufficient {token} allowance for {spender}: "
            f"required {required}, allowance {allowance}"
        )


class MarketNotResolvedError(SafeError):
    """Attempted to redeem positions before market resolution."""

    def __init__(self, condition_id: str):
        self.condition_id = condition_id
        super().__init__(f"Market not resolved for condition: {condition_id}")


class SafeNotDeployedError(SafeError):
    """Safe wallet not deployed at the expected address."""

    def __init__(self, address: str):
        self.address = address
        super().__init__(f"Safe not deployed at address: {address}")

"""Custom exceptions for Safe wallet operations.

All exceptions are defined in :mod:`lume.exceptions` and re-exported here
for backwards compatibility.
"""

from lume.exceptions import (  # noqa: F401
    InsufficientAllowanceError,
    InsufficientBalanceError,
    MarketNotResolvedError,
    SafeError,
    SafeExecutionError,
    SafeNotDeployedError,
    SafeWalletError,
)

"""Tests for lume.exceptions module and exception hierarchy."""

import pytest

from lume.exceptions import (
    GraphQLError,
    InsufficientAllowanceError,
    InsufficientBalanceError,
    LumeError,
    MarketNotResolvedError,
    SafeError,
    SafeExecutionError,
    SafeNotDeployedError,
    SafeWalletError,
    WebSocketError,
)


class TestLumeError:
    """Tests for the base LumeError."""

    def test_is_exception(self):
        assert issubclass(LumeError, Exception)

    def test_message(self):
        error = LumeError("base error")
        assert str(error) == "base error"


class TestGraphQLError:
    """Tests for GraphQLError."""

    def test_inherits_lume_error(self):
        assert issubclass(GraphQLError, LumeError)

    def test_catchable_as_lume_error(self):
        with pytest.raises(LumeError):
            raise GraphQLError("query failed")


class TestWebSocketError:
    """Tests for WebSocketError."""

    def test_inherits_lume_error(self):
        assert issubclass(WebSocketError, LumeError)

    def test_catchable_as_lume_error(self):
        with pytest.raises(LumeError):
            raise WebSocketError("connection lost")


class TestSafeErrorHierarchy:
    """Tests for Safe error hierarchy under LumeError."""

    def test_safe_error_inherits_lume_error(self):
        assert issubclass(SafeError, LumeError)

    def test_safe_wallet_error_hierarchy(self):
        assert issubclass(SafeWalletError, SafeError)
        assert issubclass(SafeWalletError, LumeError)

    def test_safe_execution_error_hierarchy(self):
        assert issubclass(SafeExecutionError, SafeError)
        assert issubclass(SafeExecutionError, LumeError)

    def test_safe_not_deployed_error_hierarchy(self):
        assert issubclass(SafeNotDeployedError, SafeError)

    def test_insufficient_balance_error_hierarchy(self):
        assert issubclass(InsufficientBalanceError, SafeError)

    def test_insufficient_allowance_error_hierarchy(self):
        assert issubclass(InsufficientAllowanceError, SafeError)

    def test_market_not_resolved_error_hierarchy(self):
        assert issubclass(MarketNotResolvedError, SafeError)

    def test_catch_all_safe_errors_as_lume_error(self):
        """All Safe errors should be catchable via LumeError."""
        errors = [
            SafeError("test"),
            SafeWalletError("test"),
            SafeExecutionError("test"),
            SafeNotDeployedError("0x123"),
            InsufficientBalanceError("USDC", 100, 0),
            InsufficientAllowanceError("USDC", "0x1", 100, 0),
            MarketNotResolvedError("0xabc"),
        ]
        for error in errors:
            with pytest.raises(LumeError):
                raise error


class TestBackwardsCompatImports:
    """Test that exceptions can still be imported from old locations."""

    def test_import_from_safe_errors(self):
        from lume.safe.errors import SafeError as SE
        assert SE is SafeError

    def test_import_from_safe_errors_all(self):
        from lume.safe.errors import (
            InsufficientAllowanceError as IAE,
            InsufficientBalanceError as IBE,
            MarketNotResolvedError as MNRE,
            SafeExecutionError as SEE,
            SafeNotDeployedError as SNDE,
            SafeWalletError as SWE,
        )
        assert IAE is InsufficientAllowanceError
        assert IBE is InsufficientBalanceError
        assert MNRE is MarketNotResolvedError
        assert SEE is SafeExecutionError
        assert SNDE is SafeNotDeployedError
        assert SWE is SafeWalletError

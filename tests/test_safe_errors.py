"""Tests for Safe custom exceptions."""

import pytest

from lume_market_maker.safe.errors import (
    InsufficientAllowanceError,
    InsufficientBalanceError,
    MarketNotResolvedError,
    SafeError,
    SafeExecutionError,
    SafeNotDeployedError,
    SafeWalletError,
)


class TestSafeError:
    """Tests for base SafeError."""

    def test_safe_error_is_exception(self):
        """Test SafeError inherits from Exception."""
        assert issubclass(SafeError, Exception)

    def test_safe_error_message(self):
        """Test SafeError with custom message."""
        error = SafeError("Something went wrong")
        assert str(error) == "Something went wrong"

    def test_safe_error_can_be_raised(self):
        """Test SafeError can be raised and caught."""
        with pytest.raises(SafeError):
            raise SafeError("test error")


class TestSafeWalletError:
    """Tests for SafeWalletError."""

    def test_inherits_from_safe_error(self):
        """Test SafeWalletError inherits from SafeError."""
        assert issubclass(SafeWalletError, SafeError)

    def test_wallet_error_message(self):
        """Test SafeWalletError with message."""
        error = SafeWalletError("Wallet creation failed")
        assert str(error) == "Wallet creation failed"

    def test_catch_as_safe_error(self):
        """Test SafeWalletError can be caught as SafeError."""
        with pytest.raises(SafeError):
            raise SafeWalletError("test")


class TestSafeExecutionError:
    """Tests for SafeExecutionError."""

    def test_inherits_from_safe_error(self):
        """Test SafeExecutionError inherits from SafeError."""
        assert issubclass(SafeExecutionError, SafeError)

    def test_execution_error_message(self):
        """Test SafeExecutionError with message."""
        error = SafeExecutionError("Transaction reverted")
        assert str(error) == "Transaction reverted"


class TestInsufficientBalanceError:
    """Tests for InsufficientBalanceError."""

    def test_inherits_from_safe_error(self):
        """Test InsufficientBalanceError inherits from SafeError."""
        assert issubclass(InsufficientBalanceError, SafeError)

    def test_error_attributes(self):
        """Test error has correct attributes."""
        error = InsufficientBalanceError(
            token="USDC",
            required=1000000,
            available=500000,
        )
        assert error.token == "USDC"
        assert error.required == 1000000
        assert error.available == 500000

    def test_error_message_format(self):
        """Test error message is formatted correctly."""
        error = InsufficientBalanceError(
            token="USDC",
            required=1000000,
            available=500000,
        )
        assert "USDC" in str(error)
        assert "1000000" in str(error)
        assert "500000" in str(error)
        assert "Insufficient" in str(error)

    def test_zero_available(self):
        """Test error with zero available balance."""
        error = InsufficientBalanceError(
            token="ETH",
            required=100,
            available=0,
        )
        assert error.available == 0
        assert "0" in str(error)


class TestInsufficientAllowanceError:
    """Tests for InsufficientAllowanceError."""

    def test_inherits_from_safe_error(self):
        """Test InsufficientAllowanceError inherits from SafeError."""
        assert issubclass(InsufficientAllowanceError, SafeError)

    def test_error_attributes(self):
        """Test error has correct attributes."""
        error = InsufficientAllowanceError(
            token="USDC",
            spender="0x1234",
            required=1000000,
            allowance=0,
        )
        assert error.token == "USDC"
        assert error.spender == "0x1234"
        assert error.required == 1000000
        assert error.allowance == 0

    def test_error_message_format(self):
        """Test error message is formatted correctly."""
        error = InsufficientAllowanceError(
            token="USDC",
            spender="0x1234",
            required=1000000,
            allowance=500000,
        )
        assert "USDC" in str(error)
        assert "0x1234" in str(error)
        assert "1000000" in str(error)
        assert "500000" in str(error)


class TestMarketNotResolvedError:
    """Tests for MarketNotResolvedError."""

    def test_inherits_from_safe_error(self):
        """Test MarketNotResolvedError inherits from SafeError."""
        assert issubclass(MarketNotResolvedError, SafeError)

    def test_error_attributes(self):
        """Test error has condition_id attribute."""
        condition_id = "0xabc123def456"
        error = MarketNotResolvedError(condition_id)
        assert error.condition_id == condition_id

    def test_error_message_format(self):
        """Test error message contains condition ID."""
        condition_id = "0xabc123def456"
        error = MarketNotResolvedError(condition_id)
        assert condition_id in str(error)
        assert "not resolved" in str(error).lower()


class TestSafeNotDeployedError:
    """Tests for SafeNotDeployedError."""

    def test_inherits_from_safe_error(self):
        """Test SafeNotDeployedError inherits from SafeError."""
        assert issubclass(SafeNotDeployedError, SafeError)

    def test_error_attributes(self):
        """Test error has address attribute."""
        address = "0x1234567890123456789012345678901234567890"
        error = SafeNotDeployedError(address)
        assert error.address == address

    def test_error_message_format(self):
        """Test error message contains address."""
        address = "0x1234567890123456789012345678901234567890"
        error = SafeNotDeployedError(address)
        assert address in str(error)
        assert "not deployed" in str(error).lower()


class TestErrorHierarchy:
    """Tests for error class hierarchy."""

    def test_all_errors_inherit_from_safe_error(self):
        """Test all custom errors inherit from SafeError."""
        errors = [
            SafeWalletError,
            SafeExecutionError,
            InsufficientBalanceError,
            InsufficientAllowanceError,
            MarketNotResolvedError,
            SafeNotDeployedError,
        ]
        for error_class in errors:
            assert issubclass(error_class, SafeError), f"{error_class} should inherit from SafeError"

    def test_catch_all_with_safe_error(self):
        """Test all errors can be caught with SafeError."""
        errors_to_raise = [
            SafeWalletError("test"),
            SafeExecutionError("test"),
            InsufficientBalanceError("token", 100, 0),
            InsufficientAllowanceError("token", "spender", 100, 0),
            MarketNotResolvedError("0x123"),
            SafeNotDeployedError("0x456"),
        ]

        for error in errors_to_raise:
            try:
                raise error
            except SafeError:
                pass  # Should be caught
            except Exception:
                pytest.fail(f"{type(error).__name__} was not caught by SafeError")

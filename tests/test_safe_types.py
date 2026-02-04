"""Tests for Safe types and data classes."""

import pytest

from lume_market_maker.safe.types import (
    Operation,
    PositionBalances,
    SafeCall,
    SafeTransactionResult,
)


class TestOperation:
    """Tests for Operation enum."""

    def test_call_value(self):
        """Test CALL operation has value 0."""
        assert Operation.CALL == 0
        assert int(Operation.CALL) == 0

    def test_delegatecall_value(self):
        """Test DELEGATECALL operation has value 1."""
        assert Operation.DELEGATECALL == 1
        assert int(Operation.DELEGATECALL) == 1

    def test_operation_from_int(self):
        """Test creating Operation from int."""
        assert Operation(0) == Operation.CALL
        assert Operation(1) == Operation.DELEGATECALL

    def test_invalid_operation_raises(self):
        """Test invalid operation value raises ValueError."""
        with pytest.raises(ValueError):
            Operation(2)


class TestSafeCall:
    """Tests for SafeCall dataclass."""

    def test_create_safe_call(self):
        """Test creating a SafeCall with all fields."""
        call = SafeCall(
            target="0x1234567890123456789012345678901234567890",
            value=100,
            data=b"\x01\x02\x03",
            operation=Operation.CALL,
        )
        assert call.target == "0x1234567890123456789012345678901234567890"
        assert call.value == 100
        assert call.data == b"\x01\x02\x03"
        assert call.operation == Operation.CALL

    def test_safe_call_default_operation(self):
        """Test SafeCall defaults to CALL operation."""
        call = SafeCall(
            target="0x1234567890123456789012345678901234567890",
            value=0,
            data=b"",
        )
        assert call.operation == Operation.CALL

    def test_safe_call_delegatecall(self):
        """Test SafeCall with DELEGATECALL operation."""
        call = SafeCall(
            target="0x1234567890123456789012345678901234567890",
            value=0,
            data=b"",
            operation=Operation.DELEGATECALL,
        )
        assert call.operation == Operation.DELEGATECALL

    def test_safe_call_is_frozen(self):
        """Test SafeCall is immutable."""
        call = SafeCall(
            target="0x1234567890123456789012345678901234567890",
            value=0,
            data=b"",
        )
        with pytest.raises(AttributeError):
            call.value = 100


class TestSafeTransactionResult:
    """Tests for SafeTransactionResult dataclass."""

    def test_create_result(self):
        """Test creating a SafeTransactionResult."""
        result = SafeTransactionResult(
            tx_hash="0xabc123",
            safe_tx_hash="0xdef456",
            nonce=5,
            executed=True,
        )
        assert result.tx_hash == "0xabc123"
        assert result.safe_tx_hash == "0xdef456"
        assert result.nonce == 5
        assert result.executed is True

    def test_result_not_executed(self):
        """Test result with executed=False."""
        result = SafeTransactionResult(
            tx_hash="",
            safe_tx_hash="0xdef456",
            nonce=5,
            executed=False,
        )
        assert result.executed is False

    def test_result_is_frozen(self):
        """Test SafeTransactionResult is immutable."""
        result = SafeTransactionResult(
            tx_hash="0xabc",
            safe_tx_hash="0xdef",
            nonce=1,
            executed=True,
        )
        with pytest.raises(AttributeError):
            result.executed = False


class TestPositionBalances:
    """Tests for PositionBalances dataclass."""

    def test_create_position_balances(self):
        """Test creating PositionBalances."""
        balances = PositionBalances(
            yes_balance=1000000,
            no_balance=500000,
            yes_token_id=12345,
            no_token_id=67890,
        )
        assert balances.yes_balance == 1000000
        assert balances.no_balance == 500000
        assert balances.yes_token_id == 12345
        assert balances.no_token_id == 67890

    def test_position_balances_zero(self):
        """Test PositionBalances with zero balances."""
        balances = PositionBalances(
            yes_balance=0,
            no_balance=0,
            yes_token_id=1,
            no_token_id=2,
        )
        assert balances.yes_balance == 0
        assert balances.no_balance == 0

    def test_position_balances_is_frozen(self):
        """Test PositionBalances is immutable."""
        balances = PositionBalances(
            yes_balance=100,
            no_balance=200,
            yes_token_id=1,
            no_token_id=2,
        )
        with pytest.raises(AttributeError):
            balances.yes_balance = 500

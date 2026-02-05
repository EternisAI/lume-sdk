"""Tests for lume.utils module."""

from decimal import Decimal

from lume.utils import from_atomic, generate_wallet, to_atomic


class TestGenerateWallet:
    """Tests for generate_wallet()."""

    def test_returns_tuple(self):
        """Should return a (private_key, address) tuple."""
        result = generate_wallet()
        assert isinstance(result, tuple)
        assert len(result) == 2

    def test_address_format(self):
        """Address should be a 0x-prefixed hex string."""
        _, address = generate_wallet()
        assert address.startswith("0x")
        assert len(address) == 42

    def test_private_key_format(self):
        """Private key should be a hex string."""
        private_key, _ = generate_wallet()
        # Should be valid hex (with or without 0x)
        hex_key = private_key.removeprefix("0x")
        assert len(hex_key) == 64
        int(hex_key, 16)  # Should not raise

    def test_unique_wallets(self):
        """Each call should produce a different wallet."""
        w1 = generate_wallet()
        w2 = generate_wallet()
        assert w1[0] != w2[0]
        assert w1[1] != w2[1]


class TestToAtomic:
    """Tests for to_atomic()."""

    def test_integer(self):
        assert to_atomic(1) == 1_000_000

    def test_float(self):
        assert to_atomic(0.5) == 500_000

    def test_string(self):
        assert to_atomic("1.5") == 1_500_000

    def test_decimal(self):
        assert to_atomic(Decimal("0.25")) == 250_000

    def test_zero(self):
        assert to_atomic(0) == 0

    def test_large_value(self):
        assert to_atomic(1000) == 1_000_000_000

    def test_truncates_beyond_six_decimals(self):
        """Should truncate (round down) beyond 6 decimal places."""
        assert to_atomic(0.1234567) == 123_456
        assert to_atomic(0.1234569) == 123_456

    def test_small_value(self):
        assert to_atomic(0.000001) == 1

    def test_sub_atomic(self):
        """Values smaller than 1 atomic unit should become 0."""
        assert to_atomic(0.0000001) == 0


class TestFromAtomic:
    """Tests for from_atomic()."""

    def test_basic(self):
        assert from_atomic(1_000_000) == Decimal("1")

    def test_fractional(self):
        assert from_atomic(500_000) == Decimal("0.5")

    def test_zero(self):
        assert from_atomic(0) == Decimal("0")

    def test_one_unit(self):
        assert from_atomic(1) == Decimal("0.000001")

    def test_returns_decimal(self):
        result = from_atomic(1_500_000)
        assert isinstance(result, Decimal)

    def test_roundtrip(self):
        """to_atomic and from_atomic should be inverse operations."""
        original = Decimal("1.5")
        assert from_atomic(to_atomic(original)) == original

    def test_roundtrip_float(self):
        """Roundtrip with a common float value."""
        assert from_atomic(to_atomic(0.50)) == Decimal("0.5")

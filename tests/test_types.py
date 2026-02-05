"""Tests for type helper properties."""

from decimal import Decimal

from lume.types import (
    Event,
    Market,
    Order,
    OrderBook,
    OrderBookLevel,
    Outcome,
)


# --- Fixtures ---

def _make_outcome(label="YES", id="o1", token_id="t1"):
    return Outcome(id=id, label=label, token_id=token_id)


def _make_order(**overrides):
    defaults = dict(
        id="order-1",
        market_id="m1",
        outcome_id="o1",
        user_id="u1",
        side="BUY",
        type="LIMIT",
        status="OPEN",
        time_in_force="GTC",
        price="500000",       # 0.50
        shares="10000000",    # 10
        filled_shares="0",
        collateral_locked="5000000",
        fee_amount="0",
        eoa_wallet="0x1234",
        created_at="2025-01-01T00:00:00Z",
        updated_at="2025-01-01T00:00:00Z",
        expires_at="2025-01-08T00:00:00Z",
    )
    defaults.update(overrides)
    return Order(**defaults)


def _make_level(price, shares):
    return OrderBookLevel(price=str(price), shares=str(shares))


def _make_orderbook(bids=None, asks=None):
    return OrderBook(
        outcome=_make_outcome(),
        bids=bids or [],
        asks=asks or [],
    )


# --- Order tests ---

class TestOrderHelpers:
    def test_price_decimal(self):
        order = _make_order(price="500000")
        assert order.price_decimal == Decimal("0.5")

    def test_shares_decimal(self):
        order = _make_order(shares="10000000")
        assert order.shares_decimal == Decimal("10")

    def test_filled_shares_decimal(self):
        order = _make_order(filled_shares="5000000")
        assert order.filled_shares_decimal == Decimal("5")

    def test_fill_percentage_zero(self):
        order = _make_order(shares="10000000", filled_shares="0")
        assert order.fill_percentage == 0.0

    def test_fill_percentage_half(self):
        order = _make_order(shares="10000000", filled_shares="5000000")
        assert order.fill_percentage == 50.0

    def test_fill_percentage_full(self):
        order = _make_order(shares="10000000", filled_shares="10000000")
        assert order.fill_percentage == 100.0

    def test_fill_percentage_zero_shares(self):
        order = _make_order(shares="0", filled_shares="0")
        assert order.fill_percentage == 0.0

    def test_is_filled_true(self):
        order = _make_order(status="FILLED")
        assert order.is_filled is True

    def test_is_filled_false(self):
        order = _make_order(status="OPEN")
        assert order.is_filled is False

    def test_is_open_when_open(self):
        order = _make_order(status="OPEN")
        assert order.is_open is True

    def test_is_open_when_partially_filled(self):
        order = _make_order(status="PARTIALLY_FILLED")
        assert order.is_open is True

    def test_is_open_when_filled(self):
        order = _make_order(status="FILLED")
        assert order.is_open is False

    def test_is_open_when_cancelled(self):
        order = _make_order(status="CANCELLED")
        assert order.is_open is False

    def test_repr(self):
        order = _make_order(id="abc", side="BUY", status="OPEN",
                            price="500000", shares="10000000",
                            filled_shares="0")
        r = repr(order)
        assert "Order(" in r
        assert "abc" in r
        assert "BUY" in r
        assert "OPEN" in r


# --- OrderBookLevel tests ---

class TestOrderBookLevelHelpers:
    def test_price_decimal(self):
        level = _make_level(500000, 10000000)
        assert level.price_decimal == Decimal("0.5")

    def test_shares_decimal(self):
        level = _make_level(500000, 10000000)
        assert level.shares_decimal == Decimal("10")

    def test_repr(self):
        level = _make_level(500000, 10000000)
        r = repr(level)
        assert "OrderBookLevel(" in r


# --- OrderBook tests ---

class TestOrderBookHelpers:
    def test_best_bid_empty(self):
        book = _make_orderbook(bids=[])
        assert book.best_bid is None

    def test_best_bid(self):
        bids = [_make_level(400000, 5), _make_level(500000, 10), _make_level(450000, 8)]
        book = _make_orderbook(bids=bids)
        assert book.best_bid.price == "500000"

    def test_best_ask_empty(self):
        book = _make_orderbook(asks=[])
        assert book.best_ask is None

    def test_best_ask(self):
        asks = [_make_level(600000, 5), _make_level(550000, 10), _make_level(700000, 8)]
        book = _make_orderbook(asks=asks)
        assert book.best_ask.price == "550000"

    def test_spread_both_sides(self):
        bids = [_make_level(490000, 5)]
        asks = [_make_level(510000, 5)]
        book = _make_orderbook(bids=bids, asks=asks)
        assert book.spread == Decimal("0.02")

    def test_spread_missing_bids(self):
        asks = [_make_level(510000, 5)]
        book = _make_orderbook(bids=[], asks=asks)
        assert book.spread is None

    def test_spread_missing_asks(self):
        bids = [_make_level(490000, 5)]
        book = _make_orderbook(bids=bids, asks=[])
        assert book.spread is None

    def test_mid_price(self):
        bids = [_make_level(490000, 5)]
        asks = [_make_level(510000, 5)]
        book = _make_orderbook(bids=bids, asks=asks)
        assert book.mid_price == Decimal("0.5")

    def test_mid_price_none(self):
        book = _make_orderbook()
        assert book.mid_price is None

    def test_repr(self):
        book = _make_orderbook(
            bids=[_make_level(490000, 5)],
            asks=[_make_level(510000, 5), _make_level(520000, 3)],
        )
        r = repr(book)
        assert "OrderBook(" in r
        assert "YES" in r
        assert "bids=1" in r
        assert "asks=2" in r


# --- Outcome/Market/Event repr tests ---

class TestRepr:
    def test_outcome_repr(self):
        o = _make_outcome(label="NO", id="o2")
        r = repr(o)
        assert "Outcome(" in r
        assert "NO" in r

    def test_market_repr(self):
        m = Market(id="m1", outcomes=[_make_outcome()], question="Will it rain?")
        r = repr(m)
        assert "Market(" in r
        assert "Will it rain?" in r

    def test_market_repr_fallback_slug(self):
        m = Market(id="m1", outcomes=[], slug="rain-market")
        r = repr(m)
        assert "rain-market" in r

    def test_market_repr_fallback_id(self):
        m = Market(id="m1", outcomes=[])
        r = repr(m)
        assert "m1" in r

    def test_event_repr(self):
        e = Event(
            id="e1", slug="rain", title="Rain Event",
            status="ACTIVE", category="Weather", tags=[], markets=[],
        )
        r = repr(e)
        assert "Event(" in r
        assert "Rain Event" in r
        assert "ACTIVE" in r
        assert "markets=0" in r

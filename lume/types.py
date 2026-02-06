"""Type definitions for Lume."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum


class OnboardingStep(str, Enum):
    """Wallet user onboarding step."""

    SAFE_DEPLOYMENT = "SAFE_DEPLOYMENT"
    CONTRACT_APPROVALS = "CONTRACT_APPROVALS"
    RELAY_FEE_PAYMENT = "RELAY_FEE_PAYMENT"


@dataclass
class OnboardingStatus:
    """Wallet user onboarding status for relay activation."""

    safe_deployed: bool
    approvals_completed: bool
    relay_fee_paid: bool
    is_fully_onboarded: bool
    next_step: OnboardingStep | None = None

    def __repr__(self) -> str:
        if self.is_fully_onboarded:
            return "OnboardingStatus(fully_onboarded=True)"
        return f"OnboardingStatus(next_step={self.next_step!r})"


@dataclass
class RelayResponse:
    """Response from relaying a transaction."""

    success: bool
    tx_hash: str | None = None
    message: str | None = None
    error: str | None = None

    def __repr__(self) -> str:
        if self.success:
            return f"RelayResponse(success=True, tx_hash={self.tx_hash!r})"
        return f"RelayResponse(success=False, error={self.error!r})"


class OrderSide(str, Enum):
    """Order side enum."""

    BUY = "BUY"
    SELL = "SELL"


class OrderType(str, Enum):
    """Order type enum."""

    LIMIT = "LIMIT"


@dataclass
class OrderArgs:
    """
    Arguments for creating an order.

    Args:
        market_id: Market UUID
        side: Order side (BUY or SELL)
        outcome: Outcome label (e.g., "YES", "NO", or any custom outcome label)
        price: Price per share in decimal format (0.01 to 0.99)
        size: Number of shares in decimal format (e.g., 10.5 shares)
        expiration: Optional unix timestamp for order expiration (default: None = 0)
    """

    market_id: str
    side: OrderSide
    outcome: str  # Outcome label like "YES", "NO", etc.
    price: float
    size: float
    expiration: int | None = None  # Optional unix timestamp (None = 0)

    def print_order(self) -> None:
        """Print formatted order details."""
        from datetime import datetime

        print(f"\nPlacing {self.side.value} order:")
        print(f"{'Market':<30s}: {self.market_id}")
        print(f"{'Outcome':<30s}: {self.outcome}")
        print(f"{'Price':<30s}: ${self.price}")
        print(f"{'Size':<30s}: {self.size} shares")
        print(f"{'Total':<30s}: ${self.price * self.size:.2f}")

        if self.expiration is not None:
            exp_date = datetime.fromtimestamp(self.expiration).strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            print(f"{'Expiration':<30s}: {exp_date} ({self.expiration})")
        else:
            print(f"{'Expiration':<30s}: 0 (no expiration)")


@dataclass
class Outcome:
    """Market outcome data."""

    id: str
    label: str
    token_id: str

    def __repr__(self) -> str:
        return f"Outcome(id={self.id!r}, label={self.label!r})"


@dataclass
class Market:
    """Market data."""

    id: str
    outcomes: list[Outcome]
    condition_id: str | None = None
    slug: str | None = None
    question: str | None = None
    is_neg_risk: bool | None = None

    def __repr__(self) -> str:
        q = self.question or self.slug or self.id
        return f"Market(id={self.id!r}, question={q!r}, outcomes={len(self.outcomes)})"


@dataclass
class Event:
    """Event data."""

    id: str
    slug: str
    title: str
    status: str
    category: str
    tags: list[str]
    markets: list[Market]
    resolution_criteria: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    created_at: str | None = None
    image_url: str | None = None
    volume: str | None = None
    liquidity: str | None = None
    open_interest: str | None = None
    is_neg_risk: bool | None = None

    def __repr__(self) -> str:
        return (
            f"Event(id={self.id!r}, title={self.title!r}, "
            f"status={self.status!r}, markets={len(self.markets)})"
        )


@dataclass
class SignedOrder:
    """Signed order data."""

    salt: str
    maker: str
    signer: str
    taker: str
    token_id: str
    maker_amount: str
    taker_amount: str
    expiration: str
    nonce: str
    fee_rate_bps: str
    side: int
    signature_type: int
    signature: str

    def to_dict(self) -> dict:
        """Convert to dictionary for GraphQL mutation."""
        return {
            "salt": self.salt,
            "maker": self.maker,
            "signer": self.signer,
            "taker": self.taker,
            "tokenId": self.token_id,
            "makerAmount": self.maker_amount,
            "takerAmount": self.taker_amount,
            "expiration": self.expiration,
            "nonce": self.nonce,
            "feeRateBps": self.fee_rate_bps,
            "side": self.side,  # Keep as int (uint8)
            "signatureType": self.signature_type,  # Keep as int
            "signature": self.signature,
        }


@dataclass
class Order:
    """Order data from API."""

    id: str
    market_id: str
    outcome_id: str
    user_id: str
    side: str
    type: str
    status: str
    time_in_force: str
    price: str
    shares: str
    filled_shares: str
    collateral_locked: str
    fee_amount: str
    eoa_wallet: str
    created_at: str
    updated_at: str
    expires_at: str

    def __repr__(self) -> str:
        return (
            f"Order(id={self.id!r}, side={self.side!r}, status={self.status!r}, "
            f"price={self.price!r}, shares={self.shares!r}, "
            f"filled={self.filled_shares!r})"
        )

    @property
    def price_decimal(self) -> Decimal:
        """Price as a :class:`~decimal.Decimal` (atomic units ÷ 1e6)."""
        return Decimal(self.price) / Decimal("1000000")

    @property
    def shares_decimal(self) -> Decimal:
        """Total shares as a :class:`~decimal.Decimal` (atomic units ÷ 1e6)."""
        return Decimal(self.shares) / Decimal("1000000")

    @property
    def filled_shares_decimal(self) -> Decimal:
        """Filled shares as a :class:`~decimal.Decimal` (atomic units ÷ 1e6)."""
        return Decimal(self.filled_shares) / Decimal("1000000")

    @property
    def fill_percentage(self) -> float:
        """Percentage of the order that has been filled (0.0–100.0)."""
        total = int(self.shares)
        if total == 0:
            return 0.0
        return float(int(self.filled_shares) / total * 100)

    @property
    def is_filled(self) -> bool:
        """Whether the order is fully filled."""
        return self.status == "FILLED"

    @property
    def is_open(self) -> bool:
        """Whether the order is open or partially filled."""
        return self.status in ("OPEN", "PARTIALLY_FILLED")


@dataclass
class OrderBookLevel:
    """Order book level (price and size)."""

    price: str
    shares: str

    def __repr__(self) -> str:
        return f"OrderBookLevel(price={self.price!r}, shares={self.shares!r})"

    @property
    def price_decimal(self) -> Decimal:
        """Price as a :class:`~decimal.Decimal` (atomic units ÷ 1e6)."""
        return Decimal(self.price) / Decimal("1000000")

    @property
    def shares_decimal(self) -> Decimal:
        """Shares as a :class:`~decimal.Decimal` (atomic units ÷ 1e6)."""
        return Decimal(self.shares) / Decimal("1000000")


@dataclass
class OrderBook:
    """Order book data."""

    outcome: Outcome
    bids: list[OrderBookLevel]
    asks: list[OrderBookLevel]

    def __repr__(self) -> str:
        return (
            f"OrderBook(outcome={self.outcome.label!r}, "
            f"bids={len(self.bids)}, asks={len(self.asks)})"
        )

    @property
    def best_bid(self) -> OrderBookLevel | None:
        """Highest bid level, or ``None`` if no bids."""
        if not self.bids:
            return None
        return max(self.bids, key=lambda lvl: int(lvl.price))

    @property
    def best_ask(self) -> OrderBookLevel | None:
        """Lowest ask level, or ``None`` if no asks."""
        if not self.asks:
            return None
        return min(self.asks, key=lambda lvl: int(lvl.price))

    @property
    def spread(self) -> Decimal | None:
        """Spread between best ask and best bid in human-readable units.

        Returns ``None`` if either side is empty.
        """
        bid = self.best_bid
        ask = self.best_ask
        if bid is None or ask is None:
            return None
        return ask.price_decimal - bid.price_decimal

    @property
    def mid_price(self) -> Decimal | None:
        """Mid-price between best bid and best ask in human-readable units.

        Returns ``None`` if either side is empty.
        """
        bid = self.best_bid
        ask = self.best_ask
        if bid is None or ask is None:
            return None
        return (bid.price_decimal + ask.price_decimal) / 2

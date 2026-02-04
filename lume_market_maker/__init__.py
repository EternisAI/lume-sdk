"""Lume Market Maker - Python client for Lume prediction markets."""

from lume_market_maker.amount_calculator import AmountCalculator, OrderAmounts
from lume_market_maker.client import LumeClient
from lume_market_maker.constants import (
    CTF_ADDRESS,
    CTF_EXCHANGE_ADDRESS,
    LUME_OPERATOR_ADDRESS,
    MONAD_MAINNET_CHAIN_ID,
    MONAD_TESTNET_CHAIN_ID,
    NEGRISK_ADAPTER_ADDRESS,
    NEGRISK_EXCHANGE_ADDRESS,
    SAFE_MULTISEND,
    SAFE_PROXY_FACTORY,
    SAFE_SINGLETON,
    USDC_ADDRESS,
)
from lume_market_maker.graphql import AuthenticatedGraphQLClient, GraphQLClient, GraphQLError
from lume_market_maker.safe import (
    InsufficientAllowanceError,
    InsufficientBalanceError,
    MarketNotResolvedError,
    Operation,
    PositionBalances,
    SafeCall,
    SafeError,
    SafeExecutionError,
    SafeExecutor,
    SafeNotDeployedError,
    SafeTransactionResult,
    SafeWalletError,
    SafeWalletManager,
)
from lume_market_maker.subscriptions import (
    OrderData,
    OrderUpdate,
    OutcomeData,
    PositionData,
    PositionUpdate,
    SettlementBatch,
    SubscriptionManager,
)
from lume_market_maker.types import (
    Event,
    Market,
    Order,
    OrderArgs,
    OrderBook,
    OrderBookLevel,
    OrderSide,
    OrderType,
    Outcome,
)
from lume_market_maker.websocket import GraphQLWebSocketClient, WebSocketError

__version__ = "0.1.0"
__all__ = [
    # Calculator
    "AmountCalculator",
    "OrderAmounts",
    # Client
    "LumeClient",
    # GraphQL
    "AuthenticatedGraphQLClient",
    "GraphQLClient",
    "GraphQLError",
    "GraphQLWebSocketClient",
    "WebSocketError",
    # Constants
    "CTF_ADDRESS",
    "CTF_EXCHANGE_ADDRESS",
    "LUME_OPERATOR_ADDRESS",
    "MONAD_MAINNET_CHAIN_ID",
    "MONAD_TESTNET_CHAIN_ID",
    "NEGRISK_ADAPTER_ADDRESS",
    "NEGRISK_EXCHANGE_ADDRESS",
    "SAFE_MULTISEND",
    "SAFE_PROXY_FACTORY",
    "SAFE_SINGLETON",
    "USDC_ADDRESS",
    # Safe
    "InsufficientAllowanceError",
    "InsufficientBalanceError",
    "MarketNotResolvedError",
    "Operation",
    "PositionBalances",
    "SafeCall",
    "SafeError",
    "SafeExecutionError",
    "SafeExecutor",
    "SafeNotDeployedError",
    "SafeTransactionResult",
    "SafeWalletError",
    "SafeWalletManager",
    # Subscriptions
    "OrderData",
    "OrderUpdate",
    "OutcomeData",
    "PositionData",
    "PositionUpdate",
    "SettlementBatch",
    "SubscriptionManager",
    # Types
    "Event",
    "Market",
    "Order",
    "OrderArgs",
    "OrderBook",
    "OrderBookLevel",
    "OrderSide",
    "OrderType",
    "Outcome",
]

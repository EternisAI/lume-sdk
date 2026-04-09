"""Lume - Python SDK for Lume prediction markets."""

from lume.agent import (
    AgentClient,
    AgentInfo,
    AgentRegistrationError,
    create_agent_from_env,
)
from lume.amount_calculator import AmountCalculator, OrderAmounts
from lume.client import LumeClient
from lume.constants import (
    CTF_ADDRESS,
    CTF_EXCHANGE_ADDRESS,
    DEFAULT_RPC_URL,
    FEE_RECIPIENT_ADDRESS,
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
from lume.exceptions import (
    AuthenticationError,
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
from lume.graphql import AuthenticatedGraphQLClient, GraphQLClient
from lume.safe import (
    Operation,
    PositionBalances,
    SafeCall,
    SafeExecutor,
    SafeTransactionResult,
    SafeWalletManager,
)
from lume.subscriptions import (
    OrderData,
    OrderUpdate,
    OutcomeData,
    PositionData,
    PositionUpdate,
    SettlementBatch,
    SubscriptionManager,
)
from lume.types import (
    Event,
    Market,
    OnboardingStatus,
    OnboardingStep,
    Order,
    OrderArgs,
    OrderBook,
    OrderBookLevel,
    OrderSide,
    OrderType,
    Outcome,
    RelayResponse,
)
from lume.utils import (
    DEFAULT_KEYSTORE_PATH,
    decrypt_private_key,
    encrypt_private_key,
    from_atomic,
    generate_wallet,
    keystore_exists,
    load_keystore,
    save_keystore,
    to_atomic,
)
from lume.websocket import GraphQLWebSocketClient

__version__ = "0.1.0"
__all__ = [
    # Agent
    "AgentClient",
    "AgentInfo",
    "AgentRegistrationError",
    "create_agent_from_env",
    # Calculator
    "AmountCalculator",
    "OrderAmounts",
    # Client
    "LumeClient",
    # Exceptions
    "AuthenticationError",
    "LumeError",
    "GraphQLError",
    "WebSocketError",
    # GraphQL
    "AuthenticatedGraphQLClient",
    "GraphQLClient",
    "GraphQLWebSocketClient",
    # Constants
    "CTF_ADDRESS",
    "CTF_EXCHANGE_ADDRESS",
    "DEFAULT_RPC_URL",
    "FEE_RECIPIENT_ADDRESS",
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
    # Utils
    "DEFAULT_KEYSTORE_PATH",
    "decrypt_private_key",
    "encrypt_private_key",
    "from_atomic",
    "generate_wallet",
    "keystore_exists",
    "load_keystore",
    "save_keystore",
    "to_atomic",
    # Types
    "Event",
    "Market",
    "OnboardingStatus",
    "OnboardingStep",
    "Order",
    "OrderArgs",
    "OrderBook",
    "OrderBookLevel",
    "OrderSide",
    "OrderType",
    "Outcome",
    "RelayResponse",
]

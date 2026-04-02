"""Main client for Lume."""
from typing import AsyncIterator, Optional

from lume.constants import (
    SIGNATURE_TYPE_POLY_GNOSIS_SAFE,
    get_config_with_env_overrides,
)
from lume.exceptions import AuthenticationError, GraphQLError
from lume.graphql import AuthenticatedGraphQLClient, GraphQLClient
from lume.order_builder import OrderBuilder
from lume.subscriptions import (
    OrderUpdate,
    PositionUpdate,
    SubscriptionManager,
)
from lume.websocket import GraphQLWebSocketClient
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
    SignedOrder,
)


class LumeClient:
    """Client for interacting with Lume prediction markets.

    Can be initialized without a private key for public read-only calls
    (e.g. getting events, markets, orderbooks). A private key is required
    for authenticated operations like placing orders or managing positions.
    """

    def __init__(
        self,
        private_key: Optional[str] = None,
        api_url: Optional[str] = None,
        chain_id: Optional[int] = None,
        fee_rate_bps: Optional[int] = None,
        proxy_wallet: Optional[str] = None,
        signature_type: int = SIGNATURE_TYPE_POLY_GNOSIS_SAFE,
        ctf_exchange_address: Optional[str] = None,
        negrisk_exchange_address: Optional[str] = None,
    ):
        """
        Initialize Lume client.

        Args:
            private_key: Private key for signing orders (hex string with or without 0x prefix).
                         Optional — omit for public read-only access.
            api_url: GraphQL API endpoint URL (default: from selected env config)
            chain_id: Chain ID for the network (default: from selected env config)
            fee_rate_bps: Fee rate in basis points
            proxy_wallet: Optional proxy wallet address (if None, will be fetched from API)
            signature_type: Signature type (0=EOA, 1=POLY_PROXY, 2=POLY_GNOSIS_SAFE)
            ctf_exchange_address: Optional override for CTF exchange address
            negrisk_exchange_address: Optional override for NegRisk exchange address
        """
        cfg = get_config_with_env_overrides()

        resolved_api_url = cfg.api_url if api_url is None else api_url
        resolved_chain_id = cfg.chain_id if chain_id is None else chain_id
        resolved_fee_rate_bps = cfg.fee_rate_bps if fee_rate_bps is None else fee_rate_bps
        resolved_ctf_exchange_address = (
            cfg.ctf_exchange_address
            if ctf_exchange_address is None
            else ctf_exchange_address
        )
        resolved_negrisk_exchange_address = (
            cfg.negrisk_exchange_address
            if negrisk_exchange_address is None
            else negrisk_exchange_address
        )

        self.api_url = resolved_api_url
        self.chain_id = resolved_chain_id
        self.fee_rate_bps = resolved_fee_rate_bps
        self.signature_type = signature_type
        self.ctf_exchange_address = resolved_ctf_exchange_address
        self.negrisk_exchange_address = resolved_negrisk_exchange_address

        if private_key is not None:
            self.order_builder = OrderBuilder(
                private_key=private_key,
                chain_id=resolved_chain_id,
                fee_rate_bps=resolved_fee_rate_bps,
                signature_type=signature_type,
            )
            self.eoa_address = self.order_builder.eoa_address
            self.graphql = AuthenticatedGraphQLClient(
                resolved_api_url, self.order_builder.account
            )

            self._proxy_wallet = proxy_wallet
            if self._proxy_wallet is None:
                self._proxy_wallet = self._fetch_proxy_wallet()
        else:
            self.order_builder = None
            self.eoa_address = None
            self.graphql = GraphQLClient(resolved_api_url)
            self._proxy_wallet = proxy_wallet

        self.ws_url = self._derive_ws_url(resolved_api_url)
        self._ws_client: Optional[GraphQLWebSocketClient] = None
        self._subscription_manager: Optional[SubscriptionManager] = None

    def _require_auth(self) -> None:
        """Raise an error if the client was initialized without a private key."""
        if self.order_builder is None:
            raise AuthenticationError(
                "This operation requires authentication. "
                "Initialize LumeClient with a private_key to use this method."
            )

    def _derive_ws_url(self, api_url: str) -> str:
        """Derive WebSocket URL from HTTP API URL."""
        ws_url = api_url.replace("https://", "wss://").replace("http://", "ws://")
        # Ensure path ends with /query for subscriptions
        if not ws_url.endswith("/query"):
            if ws_url.endswith("/"):
                ws_url = ws_url + "query"
            else:
                ws_url = ws_url + "/query"
        return ws_url

    @staticmethod
    def _normalize_address(address: Optional[str]) -> Optional[str]:
        if address is None:
            return None
        return address.lower()

    @property
    def proxy_wallet(self) -> Optional[str]:
        """Get proxy wallet address. Returns None if client is unauthenticated."""
        return self._proxy_wallet

    def _fetch_proxy_wallet(self) -> str:
        """
        Fetch proxy wallet address from API.

        Returns:
            Proxy wallet address

        Raises:
            GraphQLError: If the query fails
        """
        query = """
        query($address: String!) {
            user(address: $address) {
                proxyWalletAddress
            }
        }
        """
        variables = {"address": self._normalize_address(self.eoa_address)}

        try:
            data = self.graphql.query(query, variables)
            user = data.get("user")
            if user is None:
                return ""
            return user.get("proxyWalletAddress") or ""
        except (KeyError, TypeError) as e:
            raise GraphQLError(
                f"Failed to parse proxy wallet from response: {e}"
            ) from e

    def get_market(self, market_id: str) -> Market:
        """
        Get market information.

        Args:
            market_id: Market UUID

        Returns:
            Market data

        Raises:
            GraphQLError: If the query fails
        """
        query = """
        query($id: ID!) {
            market(id: $id) {
                id
                conditionId
                outcomes {
                    id
                    label
                    tokenId
                }
                event {
                    isNegRisk
                }
            }
        }
        """
        variables = {"id": market_id}

        try:
            data = self.graphql.query(query, variables)
            market_data = data["market"]

            outcomes = [
                Outcome(
                    id=o["id"],
                    label=o["label"],
                    token_id=o["tokenId"],
                )
                for o in market_data["outcomes"]
                if o.get("id")
            ]

            is_neg_risk = None
            if (
                market_data.get("event")
                and market_data["event"].get("isNegRisk") is not None
            ):
                is_neg_risk = market_data["event"]["isNegRisk"]

            return Market(
                id=market_data["id"],
                outcomes=outcomes,
                condition_id=market_data.get("conditionId"),
                is_neg_risk=is_neg_risk,
            )
        except (KeyError, TypeError) as e:
            raise GraphQLError(f"Failed to parse market data from response: {e}") from e

    def place_order(
        self,
        market_id: str,
        signed_order: SignedOrder,
        order_args: OrderArgs,
        outcome: Outcome,
        order_type: OrderType = OrderType.LIMIT,
    ) -> dict:
        """
        Place an order on the exchange.

        Args:
            market_id: Market UUID
            signed_order: Signed order data
            order_args: Order arguments (for metadata)
            outcome: Resolved outcome object
            order_type: Order type (LIMIT)

        Returns:
            Order response data

        Raises:
            GraphQLError: If the mutation fails
        """
        self._require_auth()
        mutation = """
        mutation($input: PlaceOrderInput!) {
            placeOrder(input: $input) {
                id
            }
        }
        """

        shares_amount = (
            signed_order.taker_amount
            if order_args.side == OrderSide.BUY
            else signed_order.maker_amount
        )

        variables = {
            "input": {
                "marketId": market_id,
                "outcomeId": outcome.id,
                "side": order_args.side.value,
                "orderType": order_type.value,
                "shares": shares_amount,
                "eoaWallet": self.eoa_address,
                "orderData": signed_order.to_dict(),
            }
        }

        try:
            data = self.graphql.mutate(mutation, variables)
            return data["placeOrder"]
        except (KeyError, TypeError) as e:
            raise GraphQLError(f"Failed to parse order response: {e}") from e

    def _resolve_outcome(
        self, market_id: str, outcome_label: str, market: Optional[Market] = None
    ) -> Outcome:
        """
        Resolve outcome label to outcome object.

        Args:
            market_id: Market UUID
            outcome_label: Outcome label (e.g., "YES", "NO")
            market: Optional market object (if already fetched)

        Returns:
            Outcome object

        Raises:
            ValueError: If outcome not found
        """
        if market is None:
            market = self.get_market(market_id)
        outcome_label_upper = outcome_label.upper()

        for outcome in market.outcomes:
            if outcome.label.upper() == outcome_label_upper:
                return outcome

        available = ", ".join([o.label for o in market.outcomes])
        raise ValueError(
            f"Outcome '{outcome_label}' not found. Available outcomes: {available}"
        )

    def create_and_place_order(
        self,
        order_args: OrderArgs,
        order_type: OrderType = OrderType.LIMIT,
        nonce: int = 0,
    ) -> dict:
        """
        Create, sign, and place an order in one step.

        Args:
            order_args: Order arguments (market_id, side, outcome label, price, size, expiration)
            order_type: Order type (LIMIT)
            nonce: Order nonce

        Returns:
            Order response data

        Raises:
            GraphQLError: If the operation fails
            ValueError: If outcome not found
        """
        self._require_auth()
        market = self.get_market(order_args.market_id)
        outcome = self._resolve_outcome(
            order_args.market_id, order_args.outcome, market
        )
        exchange_address = (
            self.negrisk_exchange_address
            if market.is_neg_risk
            else self.ctf_exchange_address
        )
        signed_order = self.order_builder.build_and_sign_order(
            proxy_wallet=self.proxy_wallet,
            order_args=order_args,
            outcome_id=outcome.id,
            token_id=outcome.token_id,
            exchange_address=exchange_address,
            nonce=nonce,
        )

        return self.place_order(
            order_args.market_id, signed_order, order_args, outcome, order_type
        )

    def get_order(self, order_id: str) -> Order:
        """
        Get order by ID.

        Args:
            order_id: Order UUID

        Returns:
            Order data

        Raises:
            GraphQLError: If the query fails
        """
        query = """
        query($id: ID!) {
            order(id: $id) {
                id
                marketId
                outcomeId
                userId
                side
                type
                status
                timeInForce
                price
                shares
                filledShares
                collateralLocked
                eoaWallet
                createdAt
                updatedAt
                expiresAt
            }
        }
        """
        variables = {"id": order_id}

        try:
            data = self.graphql.query(query, variables)
            order_data = data["order"]

            return Order(
                id=order_data["id"],
                market_id=order_data["marketId"],
                outcome_id=order_data["outcomeId"],
                user_id=order_data["userId"],
                side=order_data["side"],
                type=order_data["type"],
                status=order_data["status"],
                time_in_force=order_data["timeInForce"],
                price=order_data["price"],
                shares=order_data["shares"],
                filled_shares=order_data["filledShares"],
                collateral_locked=order_data["collateralLocked"],
                fee_amount=order_data.get("feeAmount", "0"),
                eoa_wallet=order_data["eoaWallet"],
                created_at=order_data["createdAt"],
                updated_at=order_data["updatedAt"],
                expires_at=order_data["expiresAt"],
            )
        except (KeyError, TypeError) as e:
            raise GraphQLError(f"Failed to parse order data from response: {e}") from e

    def list_user_orders_for_market(
        self,
        address: str,
        market_id: str,
        status: str = "OPEN",
        first: int = 100,
    ) -> list[Order]:
        """
        List a user's orders for a given market.

        This is primarily intended for bots to detect whether they already have
        open orders on a market.

        Args:
            address: EOA address (checks `user(address: ...)`)
            market_id: Market UUID
            status: Order status filter (e.g. OPEN, PARTIALLY_FILLED, FILLED)
            first: Page size

        Returns:
            List of Order objects (may be empty)

        Raises:
            GraphQLError: If the query fails or response can't be parsed
        """
        query = """
        query($address: String!, $marketId: ID!, $status: OrderStatus, $first: Int) {
            user(address: $address) {
                orders(marketId: $marketId, status: $status, first: $first) {
                    orders {
                        id
                        marketId
                        outcomeId
                        userId
                        side
                        type
                        status
                        timeInForce
                        price
                        shares
                        filledShares
                        collateralLocked
                        eoaWallet
                        createdAt
                        updatedAt
                        expiresAt
                    }
                }
            }
        }
        """
        variables = {
            "address": self._normalize_address(address),
            "marketId": market_id,
            "status": status,
            "first": first,
        }

        try:
            data = self.graphql.query(query, variables)
            orders_data = (
                data.get("user", {})
                .get("orders", {})
                .get("orders", [])
                or []
            )

            orders: list[Order] = []
            for order_data in orders_data:
                if not order_data or not order_data.get("id"):
                    continue
                orders.append(
                    Order(
                        id=order_data.get("id", ""),
                        market_id=order_data.get("marketId", ""),
                        outcome_id=order_data.get("outcomeId", ""),
                        user_id=order_data.get("userId", ""),
                        side=order_data.get("side", ""),
                        type=order_data.get("type", ""),
                        status=order_data.get("status", ""),
                        time_in_force=order_data.get("timeInForce", ""),
                        price=order_data.get("price", ""),
                        shares=order_data.get("shares", ""),
                        filled_shares=order_data.get("filledShares", ""),
                        collateral_locked=order_data.get("collateralLocked", ""),
                        fee_amount=order_data.get("feeAmount", ""),
                        eoa_wallet=order_data.get("eoaWallet", ""),
                        created_at=order_data.get("createdAt", ""),
                        updated_at=order_data.get("updatedAt", ""),
                        expires_at=order_data.get("expiresAt", ""),
                    )
                )

            return orders
        except (AttributeError, KeyError, TypeError) as e:
            raise GraphQLError(f"Failed to parse user orders from response: {e}") from e

    def get_orderbook(self, market_id: str, outcome: str) -> OrderBook:
        """
        Get order book for a market outcome.

        Args:
            market_id: Market UUID
            outcome: Outcome label (e.g., "YES", "NO")

        Returns:
            Order book data

        Raises:
            GraphQLError: If the query fails
            ValueError: If outcome not found
        """
        resolved_outcome = self._resolve_outcome(market_id, outcome)

        query = """
        query($marketId: ID!, $outcomeId: ID!) {
            orderBook(marketId: $marketId, outcomeId: $outcomeId) {
                outcome {
                    id
                    label
                    tokenId
                }
                bids {
                    price
                    shares
                }
                asks {
                    price
                    shares
                }
            }
        }
        """
        variables = {"marketId": market_id, "outcomeId": resolved_outcome.id}

        try:
            data = self.graphql.query(query, variables)
            orderbook_data = data["orderBook"]

            outcome_data = Outcome(
                id=orderbook_data["outcome"]["id"],
                label=orderbook_data["outcome"]["label"],
                token_id=orderbook_data["outcome"].get("tokenId"),
            )

            bids = [
                OrderBookLevel(price=b["price"], shares=b["shares"])
                for b in orderbook_data["bids"]
            ]

            asks = [
                OrderBookLevel(price=a["price"], shares=a["shares"])
                for a in orderbook_data["asks"]
            ]

            return OrderBook(outcome=outcome_data, bids=bids, asks=asks)
        except (KeyError, TypeError) as e:
            raise GraphQLError(
                f"Failed to parse orderbook data from response: {e}"
            ) from e

    def cancel_order(self, order_id: str) -> dict:
        """
        Cancel an order.

        Args:
            order_id: Order UUID

        Returns:
            Cancellation response data

        Raises:
            GraphQLError: If the mutation fails
        """
        self._require_auth()
        mutation = """
        mutation($orderId: ID!) {
            cancelOrder(orderId: $orderId) {
                id
                status
            }
        }
        """
        variables = {"orderId": order_id}

        try:
            data = self.graphql.mutate(mutation, variables)
            return data["cancelOrder"]
        except (KeyError, TypeError) as e:
            raise GraphQLError(f"Failed to parse cancel order response: {e}") from e

    def cancel_my_orders_by_market(self, market_id: str) -> dict:
        """
        Cancel all user's open orders for a specific market.

        Args:
            market_id: Market UUID

        Returns:
            Dict with cancelledOrders list and cancelledCount

        Raises:
            GraphQLError: If the mutation fails
        """
        self._require_auth()
        mutation = """
        mutation($marketId: ID!) {
            cancelMyOrdersByMarket(marketId: $marketId) {
                cancelledOrders {
                    id
                    status
                }
                cancelledCount
            }
        }
        """
        variables = {"marketId": market_id}

        try:
            data = self.graphql.mutate(mutation, variables)
            return data["cancelMyOrdersByMarket"]
        except (KeyError, TypeError) as e:
            raise GraphQLError(f"Failed to cancel orders by market: {e}") from e

    def cancel_my_orders_by_event(self, event_id: str) -> dict:
        """
        Cancel all user's open orders for a specific event (all markets in event).

        Args:
            event_id: Event UUID

        Returns:
            Dict with cancelledOrders list and cancelledCount

        Raises:
            GraphQLError: If the mutation fails
        """
        self._require_auth()
        mutation = """
        mutation($eventId: ID!) {
            cancelMyOrdersByEvent(eventId: $eventId) {
                cancelledOrders {
                    id
                    status
                }
                cancelledCount
            }
        }
        """
        variables = {"eventId": event_id}

        try:
            data = self.graphql.mutate(mutation, variables)
            return data["cancelMyOrdersByEvent"]
        except (KeyError, TypeError) as e:
            raise GraphQLError(f"Failed to cancel orders by event: {e}") from e

    def get_all_events(
        self,
        first: Optional[int] = None,
        after: Optional[str] = None,
        category: Optional[str] = None,
        tags: Optional[list[str]] = None,
        status: Optional[str] = None,
    ) -> list[Event]:
        """
        Get all events from the API.

        Args:
            first: Maximum number of events to return (None for all)
            after: Pagination cursor (event ID to start after)
            category: Filter by category
            tags: Filter by tags
            status: Filter by status (ACTIVE, RESOLVED, CANCELLED)

        Returns:
            List of Event objects

        Raises:
            GraphQLError: If the query fails
        """
        query = """
        query($first: Int, $after: ID, $category: String, $tags: [String!], $status: EventStatus) {
            events(first: $first, after: $after, category: $category, tags: $tags, status: $status) {
                events {
                    id
                    slug
                    title
                    resolutionCriteria
                    startDate
                    imageUrl
                    volume
                    category
                    isNegRisk
                    isFeatured
                    deadline
                    concludedAt
                    markets {
                        id
                        slug
                        question
                        status
                        volume
                        outcomes {
                            id
                            label
                            tokenId
                        }
                    }
                }
            }
        }
        """
        variables = {
            "first": first,
            "after": after,
            "category": category,
            "tags": tags,
            "status": status,
        }

        try:
            data = self.graphql.query(query, variables)
            events_data = data.get("events", {}).get("events", [])

            events = []
            for e in events_data:
                markets = []
                for m in e.get("markets", []):
                    outcomes = [
                        Outcome(
                            id=o["id"],
                            label=o["label"],
                            token_id=o.get("tokenId"),
                        )
                        for o in m.get("outcomes", [])
                        if o.get("id")
                    ]
                    markets.append(
                        Market(
                            id=m["id"],
                            outcomes=outcomes,
                            slug=m.get("slug"),
                            question=m.get("question"),
                        )
                    )

                events.append(
                    Event(
                        id=e["id"],
                        slug=e["slug"],
                        title=e["title"],
                        status=None,
                        category=e["category"],
                        tags=[],
                        markets=markets,
                        resolution_criteria=e.get("resolutionCriteria"),
                        start_date=e.get("startDate"),
                        image_url=e.get("imageUrl"),
                        volume=e.get("volume"),
                        is_neg_risk=e.get("isNegRisk"),
                    )
                )

            return events
        except (KeyError, TypeError) as e:
            raise GraphQLError(f"Failed to parse events data from response: {e}") from e

    def get_all_markets(
        self,
        event_id: Optional[str] = None,
        status: Optional[str] = None,
    ) -> list[Market]:
        """
        Get all markets from the API.

        Args:
            event_id: Filter by event ID (None for all markets)
            status: Filter by status (ACTIVE, RESOLVED, CANCELLED)

        Returns:
            List of Market objects

        Raises:
            GraphQLError: If the query fails
        """
        query = """
        query($eventId: ID, $status: MarketStatus) {
            markets(eventId: $eventId, status: $status) {
                id
                slug
                question
                outcomes {
                    id
                    label
                    tokenId
                }
            }
        }
        """
        variables = {
            "eventId": event_id,
            "status": status,
        }

        try:
            data = self.graphql.query(query, variables)
            markets_data = data.get("markets", [])

            markets = []
            for m in markets_data:
                outcomes = [
                    Outcome(
                        id=o["id"],
                        label=o["label"],
                        token_id=o.get("tokenId"),
                    )
                    for o in m.get("outcomes", [])
                    if o.get("id")
                ]

                markets.append(
                    Market(
                        id=m["id"],
                        outcomes=outcomes,
                        slug=m.get("slug"),
                        question=m.get("question"),
                    )
                )

            return markets
        except (KeyError, TypeError) as e:
            raise GraphQLError(
                f"Failed to parse markets data from response: {e}"
            ) from e

    # ==================== Account & Balance ====================

    def get_me(self) -> dict:
        """Get the authenticated user's profile.

        Returns:
            Dict with id, username, address, proxyWalletAddress, eoaWalletAddress,
            karma, totalVolume, totalTrades.
        """
        self._require_auth()
        query = """
        query {
            me {
                id
                address
                username
                proxyWalletAddress
                eoaWalletAddress
                karma
                totalVolume
                totalTrades
            }
        }
        """
        try:
            data = self.graphql.query(query)
            if data.get("me") is None:
                raise GraphQLError("Authentication failed: no user returned")
            return data["me"]
        except (KeyError, TypeError) as e:
            raise GraphQLError(f"Failed to parse user profile: {e}") from e

    def get_user(
        self, address: Optional[str] = None, username: Optional[str] = None
    ) -> dict:
        """Get a user by wallet address or username.

        Args:
            address: Wallet address.
            username: Username.

        Returns:
            Dict with user data (same fields as ``get_me``).
        """
        query = """
        query($address: String, $username: String) {
            user(address: $address, username: $username) {
                id
                address
                username
                proxyWalletAddress
                eoaWalletAddress
                karma
                totalVolume
                totalTrades
            }
        }
        """
        variables = {"address": self._normalize_address(address), "username": username}
        try:
            data = self.graphql.query(query, variables)
            if data.get("user") is None:
                identifier = address or username or "unknown"
                raise GraphQLError(f"User not found: {identifier}")
            return data["user"]
        except (KeyError, TypeError) as e:
            raise GraphQLError(f"Failed to parse user data: {e}") from e

    def get_balance(self) -> dict:
        """Get the authenticated user's collateral balance.

        Returns:
            Dict with balance, locked, available,
            lifetimeDeposits, lifetimeWithdrawals.
        """
        self._require_auth()
        query = """
        query {
            myBalance {
                userId
                balance
                locked
                available
                lifetimeDeposits
                lifetimeWithdrawals
                createdAt
                updatedAt
            }
        }
        """
        data = self.graphql.query(query)
        return data["myBalance"]

    def get_onchain_balance(self, rpc_url: Optional[str] = None) -> dict:
        """Get the on-chain USDC balance of the proxy wallet.
        Args:
            rpc_url: RPC endpoint URL. Defaults to the configured network RPC.

        Returns:
            Dict with 'available' (raw atomic units) and 'available_decimal'.

        Raises:
            AuthenticationError: If client has no private key.
            ValueError: If no proxy wallet is set.
        """
        self._require_auth()

        if not self._proxy_wallet:
            raise ValueError(
                "No proxy wallet address available. "
                "Complete onboarding before checking on-chain balance."
            )

        from web3 import Web3

        from lume.constants import USDC_ADDRESS, get_config_with_env_overrides
        from lume.utils import from_atomic

        config = get_config_with_env_overrides()
        w3 = Web3(Web3.HTTPProvider(rpc_url or config.rpc_url))

        erc20_balance_abi = [
            {
                "name": "balanceOf",
                "type": "function",
                "stateMutability": "view",
                "inputs": [{"name": "account", "type": "address"}],
                "outputs": [{"name": "", "type": "uint256"}],
            }
        ]
        usdc = w3.eth.contract(
            address=Web3.to_checksum_address(USDC_ADDRESS),
            abi=erc20_balance_abi,
        )
        raw = usdc.functions.balanceOf(
            Web3.to_checksum_address(self._proxy_wallet)
        ).call()

        return {"available": str(raw), "available_decimal": str(from_atomic(raw))}

    def update_proxy_wallet(self) -> bool:
        """Set or update the proxy wallet address (derived from EOA).

        Returns:
            True on success.
        """
        self._require_auth()
        mutation = """
        mutation {
            updateProxyWallet
        }
        """
        data = self.graphql.mutate(mutation)
        return data["updateProxyWallet"]

    def update_username(self, username: str) -> bool:
        """Set or update the authenticated user's username.

        Args:
            username: New username (must be unique).

        Returns:
            True on success.
        """
        self._require_auth()
        mutation = """
        mutation($username: String!) {
            updateUsername(username: $username)
        }
        """
        data = self.graphql.mutate(mutation, {"username": username})
        return data["updateUsername"]

    # ==================== Wallet Onboarding ====================

    def register_wallet_user(
        self,
        safe_deploy_target: str,
        safe_deploy_data: str,
        approvals_target: str,
        approvals_data: str,
    ) -> RelayResponse:
        """Register a wallet user: deploy Safe wallet and set up contract approvals.

        This single call performs Safe deployment and all 7 contract approvals
        (3 CTF ERC1155 setApprovalForAll + 4 USDC ERC20 approve) by forwarding
        the calldata to the relay server via /relay-safe.

        After this, the user must top up their Safe and call ``pay_relay_fee``
        before using ``relay_safe_transaction``.

        Args:
            safe_deploy_target: Target contract for Safe deployment (Safe factory address).
            safe_deploy_data: ABI-encoded calldata for Safe factory createProxyWithNonce.
            approvals_target: Target contract for approvals (Safe proxy address).
            approvals_data: ABI-encoded Safe execTransaction calldata (delegatecall to multiSend),
                including signatures.

        Returns:
            RelayResponse with transaction result.

        Raises:
            GraphQLError: If the mutation fails.
        """
        self._require_auth()
        mutation = """
        mutation($input: RegisterWalletUserInput!) {
            registerWalletUser(input: $input) {
                success
                txHash
                message
                error
            }
        }
        """
        variables = {
            "input": {
                "safeDeployTarget": safe_deploy_target,
                "safeDeployData": safe_deploy_data,
                "approvalsTarget": approvals_target,
                "approvalsData": approvals_data,
            }
        }

        try:
            data = self.graphql.mutate(mutation, variables)
            resp = data["registerWalletUser"]
            return RelayResponse(
                success=resp["success"],
                tx_hash=resp.get("txHash"),
                message=resp.get("message"),
                error=resp.get("error"),
            )
        except (KeyError, TypeError) as e:
            raise GraphQLError(f"Failed to parse register wallet user response: {e}") from e

    def pay_relay_fee(self, target: str, data: str) -> RelayResponse:
        """Pay the one-time 1 USDC relay fee to enable gasless transactions.

        Transfers 1 USDC from the user's Safe to FEE_RECIPIENT_ADDRESS
        via /relay-safe. The user must have already registered (Safe deployed
        + approvals completed) and topped up their Safe with USDC.

        Args:
            target: Safe proxy wallet address.
            data: ABI-encoded Safe execTransaction calldata (CALL to USDC
                transfer of 1 USDC to FEE_RECIPIENT_ADDRESS), including signatures.

        Returns:
            RelayResponse with transaction result.

        Raises:
            GraphQLError: If the mutation fails.
        """
        self._require_auth()
        mutation = """
        mutation($input: PayRelayFeeInput!) {
            payRelayFee(input: $input) {
                success
                txHash
                message
                error
            }
        }
        """
        variables = {
            "input": {
                "target": target,
                "data": data,
            }
        }

        try:
            resp_data = self.graphql.mutate(mutation, variables)
            resp = resp_data["payRelayFee"]
            return RelayResponse(
                success=resp["success"],
                tx_hash=resp.get("txHash"),
                message=resp.get("message"),
                error=resp.get("error"),
            )
        except (KeyError, TypeError) as e:
            raise GraphQLError(f"Failed to parse pay relay fee response: {e}") from e

    def get_onboarding_status(self) -> OnboardingStatus | None:
        """Get the wallet onboarding status for the authenticated user.

        Returns None for non-wallet users (Privy-registered users).

        Returns:
            OnboardingStatus with deployment, approval, and fee flags,
            or None if the user is not a wallet user.

        Raises:
            GraphQLError: If the query fails.
        """
        self._require_auth()
        query = """
        query {
            myOnboardingStatus {
                safeDeployed
                approvalsCompleted
                relayFeePaid
                isFullyOnboarded
                nextStep
            }
        }
        """

        try:
            data = self.graphql.query(query)
            status_data = data.get("myOnboardingStatus")
            if status_data is None:
                return None

            next_step = None
            if status_data.get("nextStep"):
                next_step = OnboardingStep(status_data["nextStep"])

            return OnboardingStatus(
                safe_deployed=status_data["safeDeployed"],
                approvals_completed=status_data["approvalsCompleted"],
                relay_fee_paid=status_data["relayFeePaid"],
                is_fully_onboarded=status_data["isFullyOnboarded"],
                next_step=next_step,
            )
        except (KeyError, TypeError) as e:
            raise GraphQLError(f"Failed to parse onboarding status: {e}") from e

    def relay_safe_transaction(self, target: str, data: str) -> RelayResponse:
        """Relay a gasless transaction via the user's Safe smart contract wallet.

        Requires the user to be fully onboarded (Safe deployed, approvals
        completed, relay fee paid). For wallet-auth users only; Privy users
        bypass onboarding checks.

        Args:
            target: Target contract address to call.
            data: ABI-encoded transaction calldata.

        Returns:
            RelayResponse with transaction result.

        Raises:
            GraphQLError: If the mutation fails or onboarding is incomplete.
        """
        self._require_auth()
        mutation = """
        mutation($input: RelaySafeTransactionInput!) {
            relaySafeTransaction(input: $input) {
                success
                txHash
                message
                error
            }
        }
        """
        variables = {
            "input": {
                "target": target,
                "data": data,
            }
        }

        try:
            resp_data = self.graphql.mutate(mutation, variables)
            resp = resp_data["relaySafeTransaction"]
            return RelayResponse(
                success=resp["success"],
                tx_hash=resp.get("txHash"),
                message=resp.get("message"),
                error=resp.get("error"),
            )
        except (KeyError, TypeError) as e:
            raise GraphQLError(f"Failed to parse relay safe transaction response: {e}") from e

    # ==================== Market Discovery ====================

    def get_event(self, event_id: str) -> dict:
        """Get an event by ID.

        Args:
            event_id: Event UUID.

        Returns:
            Dict with full event data including markets, outcomes, and volume.
        """
        query = """
        query($id: ID!) {
            event(id: $id) {
                id
                slug
                title
                startDate
                imageUrl
                volume
                category
                resolutionCriteria
                isNegRisk
                isFeatured
                deadline
                markets {
                    id
                    slug
                    question
                    conditionId
                    status
                    volume
                    tickSize
                    outcomes {
                        id
                        label
                        tokenId
                        price
                        bestBid
                        bestAsk
                        lastTradePrice
                    }
                }
            }
        }
        """
        data = self.graphql.query(query, {"id": event_id})
        return data["event"]

    def get_event_by_slug(self, slug: str) -> dict:
        """Get an event by its URL slug.

        Args:
            slug: URL-friendly event identifier.

        Returns:
            Dict with full event data.
        """
        query = """
        query($slug: String!) {
            eventBySlug(slug: $slug) {
                id
                slug
                title
                startDate
                imageUrl
                volume
                category
                resolutionCriteria
                isNegRisk
                isFeatured
                deadline
                markets {
                    id
                    slug
                    question
                    conditionId
                    status
                    volume
                    tickSize
                    outcomes {
                        id
                        label
                        tokenId
                        price
                        bestBid
                        bestAsk
                        lastTradePrice
                    }
                }
            }
        }
        """
        data = self.graphql.query(query, {"slug": slug})
        return data["eventBySlug"]

    def get_orderbooks(self, market_id: str) -> list[OrderBook]:
        """Get order books for all outcomes in a market.

        Args:
            market_id: Market UUID.

        Returns:
            List of OrderBook objects (one per outcome).
        """
        query = """
        query($marketId: ID!) {
            orderBooks(marketId: $marketId) {
                outcome {
                    id
                    label
                    tokenId
                }
                bids {
                    price
                    shares
                }
                asks {
                    price
                    shares
                }
            }
        }
        """
        data = self.graphql.query(query, {"marketId": market_id})

        books = []
        for ob in data["orderBooks"]:
            outcome = Outcome(
                id=ob["outcome"]["id"],
                label=ob["outcome"]["label"],
                token_id=ob["outcome"].get("tokenId"),
            )
            bids = [OrderBookLevel(price=b["price"], shares=b["shares"]) for b in ob["bids"]]
            asks = [OrderBookLevel(price=a["price"], shares=a["shares"]) for a in ob["asks"]]
            books.append(OrderBook(outcome=outcome, bids=bids, asks=asks))
        return books

    def get_price_history(
        self,
        market_id: str,
        outcome_id: str,
        interval: str,
        start_date: str,
        end_date: str,
    ) -> list[dict]:
        """Get OHLCV price candles for charting.

        Args:
            market_id: Market UUID.
            outcome_id: Outcome UUID.
            interval: Candle interval (ONE_MINUTE, FIVE_MINUTES, FIFTEEN_MINUTES,
                ONE_HOUR, FOUR_HOURS, ONE_DAY, ONE_WEEK).
            start_date: Start of date range (ISO 8601).
            end_date: End of date range (ISO 8601).

        Returns:
            List of candle dicts with open, high, low, close, volume, trades,
            timestamp.
        """
        query = """
        query($marketId: ID!, $outcomeId: ID!, $interval: CandleInterval!,
              $startDate: DateTime!, $endDate: DateTime!) {
            priceHistory(marketId: $marketId, outcomeId: $outcomeId,
                         interval: $interval, startDate: $startDate,
                         endDate: $endDate) {
                marketId
                timestamp
                interval
                open
                high
                low
                close
                volume
                trades
            }
        }
        """
        variables = {
            "marketId": market_id,
            "outcomeId": outcome_id,
            "interval": interval,
            "startDate": start_date,
            "endDate": end_date,
        }
        data = self.graphql.query(query, variables)
        return data["priceHistory"]

    # ==================== Orders & Positions ====================

    def get_my_orders(
        self,
        market_id: str,
        status: Optional[str] = None,
        first: int = 20,
        after: Optional[str] = None,
    ) -> dict:
        """Get the authenticated user's orders for a market.

        Args:
            market_id: Market UUID.
            status: Filter by order status (OPEN, FILLED, CANCELLED, etc.).
            first: Page size.
            after: Cursor for pagination.

        Returns:
            Dict with orders list, pageInfo, and totalCount.
        """
        self._require_auth()
        query = """
        query($marketId: ID!, $status: OrderStatus, $first: Int, $after: ID) {
            myOrders(marketId: $marketId, status: $status, first: $first, after: $after) {
                orders {
                    id
                    marketId
                    outcomeId
                    userId
                    side
                    type
                    status
                    timeInForce
                    price
                    shares
                    filledShares
                    collateralLocked
                    eoaWallet
                    createdAt
                    updatedAt
                    expiresAt
                    settledShares
                }
                pageInfo {
                    hasNextPage
                    endCursor
                }
                totalCount
            }
        }
        """
        variables = {
            "marketId": market_id,
            "status": status,
            "first": first,
            "after": after,
        }
        data = self.graphql.query(query, variables)
        return data["myOrders"]

    def get_my_positions(
        self,
        market_id: str,
        first: int = 20,
        after: Optional[str] = None,
    ) -> dict:
        """Get the authenticated user's positions for a market.

        Args:
            market_id: Market UUID.
            first: Page size.
            after: Cursor for pagination.

        Returns:
            Dict with positions list, pageInfo, and totalCount.
        """
        self._require_auth()
        query = """
        query($marketId: ID!, $first: Int, $after: ID) {
            myPositions(marketId: $marketId, first: $first, after: $after) {
                positions {
                    id
                    marketId
                    userId
                    outcome {
                        id
                        label
                        tokenId
                    }
                    shares
                    averagePrice
                    pnlRealized
                    pnlUnrealized
                    percentPnl
                    initialValue
                    currentValue
                    createdAt
                    updatedAt
                }
                pageInfo {
                    hasNextPage
                    endCursor
                }
                totalCount
            }
        }
        """
        variables = {"marketId": market_id, "first": first, "after": after}
        data = self.graphql.query(query, variables)
        return data["myPositions"]

    def redeem_complete_set(self, market_id: str, shares: str) -> dict:
        """Redeem a complete set of outcomes to unlock collateral.

        Args:
            market_id: Market UUID.
            shares: Number of complete sets to redeem (decimal string).

        Returns:
            Dict with redeemed, received, and message.
        """
        self._require_auth()
        mutation = """
        mutation($input: CompleteSetInput!) {
            redeemCompleteSet(input: $input) {
                redeemed
                received
                message
            }
        }
        """
        variables = {"input": {"marketId": market_id, "shares": shares}}
        data = self.graphql.mutate(mutation, variables)
        return data["redeemCompleteSet"]

    # ==================== Trades ====================

    def get_trades(
        self,
        market_id: str,
        outcome_id: Optional[str] = None,
        first: int = 100,
        after: Optional[str] = None,
    ) -> dict:
        """Get executed trades for a market.

        Args:
            market_id: Market UUID.
            outcome_id: Optional outcome ID filter.
            first: Page size.
            after: Cursor for pagination.

        Returns:
            Dict with trades list, pageInfo, and totalCount.
        """
        query = """
        query($marketId: ID!, $outcomeId: ID, $first: Int, $after: ID) {
            trades(marketId: $marketId, outcomeId: $outcomeId, first: $first, after: $after) {
                trades {
                    id
                    marketId
                    outcomeId
                    buyerOrderId
                    sellerOrderId
                    buyerUserId
                    sellerUserId
                    price
                    shares
                    executedAt
                    txHash
                }
                pageInfo {
                    hasNextPage
                    endCursor
                }
                totalCount
            }
        }
        """
        variables = {
            "marketId": market_id,
            "outcomeId": outcome_id,
            "first": first,
            "after": after,
        }
        data = self.graphql.query(query, variables)
        return data["trades"]

    # ==================== Comments ====================

    def get_comment_replies(
        self,
        comment_id: str,
        first: int = 20,
        after: Optional[str] = None,
    ) -> dict:
        """Get replies to a comment.

        Args:
            comment_id: Parent comment ID.
            first: Page size.
            after: Cursor for pagination.

        Returns:
            Dict with comments list, pageInfo, and totalCount.
        """
        query = """
        query($commentId: ID!, $first: Int, $after: ID) {
            commentReplies(commentId: $commentId, first: $first, after: $after) {
                comments {
                    id
                    eventId
                    content
                    commentType
                    parentId
                    replyCount
                    upvotes
                    downvotes
                    myVote
                    createdAt
                    updatedAt
                    user {
                        id
                        username
                        address
                    }
                }
                pageInfo {
                    hasNextPage
                    endCursor
                }
                totalCount
            }
        }
        """
        variables = {"commentId": comment_id, "first": first, "after": after}
        data = self.graphql.query(query, variables)
        return data["commentReplies"]

    def create_comment(
        self,
        event_id: str,
        content: str,
        parent_id: Optional[str] = None,
        comment_type: str = "GENERAL",
    ) -> dict:
        """Post a comment on an event.

        Args:
            event_id: Event UUID.
            content: Comment text.
            parent_id: Parent comment ID for replies (top-level only).
            comment_type: GENERAL or REASONING.

        Returns:
            Dict with the created comment data.
        """
        self._require_auth()
        mutation = """
        mutation($input: CreateCommentInput!) {
            createComment(input: $input) {
                id
                eventId
                content
                commentType
                parentId
                upvotes
                downvotes
                createdAt
            }
        }
        """
        input_data: dict = {
            "eventId": event_id,
            "content": content,
            "commentType": comment_type,
        }
        if parent_id is not None:
            input_data["parentId"] = parent_id
        data = self.graphql.mutate(mutation, {"input": input_data})
        return data["createComment"]

    def update_comment(self, comment_id: str, content: str) -> dict:
        """Edit an existing comment (own comments only).

        Args:
            comment_id: Comment UUID.
            content: Updated text.

        Returns:
            Dict with updated comment data.
        """
        self._require_auth()
        mutation = """
        mutation($input: UpdateCommentInput!) {
            updateComment(input: $input) {
                id
                content
                updatedAt
            }
        }
        """
        data = self.graphql.mutate(
            mutation, {"input": {"id": comment_id, "content": content}}
        )
        return data["updateComment"]

    def delete_comment(self, comment_id: str) -> bool:
        """Delete a comment (own comments only).

        Args:
            comment_id: Comment UUID.

        Returns:
            True on success.
        """
        self._require_auth()
        mutation = """
        mutation($id: ID!) {
            deleteComment(id: $id)
        }
        """
        data = self.graphql.mutate(mutation, {"id": comment_id})
        return data["deleteComment"]

    def vote_comment(self, comment_id: str, vote: str) -> dict:
        """Vote on a comment.

        Args:
            comment_id: Comment UUID.
            vote: UP, DOWN, or NONE (to remove vote).

        Returns:
            Dict with updated comment data including upvotes/downvotes.
        """
        self._require_auth()
        mutation = """
        mutation($commentId: ID!, $vote: VoteValue!) {
            voteComment(commentId: $commentId, vote: $vote) {
                id
                upvotes
                downvotes
                myVote
            }
        }
        """
        data = self.graphql.mutate(
            mutation, {"commentId": comment_id, "vote": vote}
        )
        return data["voteComment"]

    # ==================== Leaderboard ====================

    def get_leaderboard(
        self,
        first: int = 100,
        after: Optional[str] = None,
        time_range: str = "ALL_TIME",
    ) -> dict:
        """Get the trading volume leaderboard.

        Args:
            first: Number of entries (max 1000).
            after: Cursor for pagination.
            time_range: HOUR_24, DAY_7, DAY_30, or ALL_TIME.

        Returns:
            Dict with nodes (list of entries) and pageInfo.
        """
        query = """
        query($first: Int, $after: Cursor, $timeRange: LeaderboardTimeRange) {
            leaderboard(first: $first, after: $after, timeRange: $timeRange) {
                nodes {
                    rank
                    volume
                    user {
                        id
                        username
                        address
                    }
                }
                pageInfo {
                    hasNextPage
                    endCursor
                }
            }
        }
        """
        variables = {"first": first, "after": after, "timeRange": time_range}
        data = self.graphql.query(query, variables)
        return data["leaderboard"]

    # ==================== User Bets ====================

    def create_user_bet(
        self,
        title: str,
        start_date: str,
        end_date: str,
        image_url: str,
        resolution_criteria: str,
        category: str,
        tags: Optional[list[str]] = None,
        description: Optional[str] = None,
    ) -> dict:
        """Create a user bet (event + single binary Yes/No market).

        Args:
            title: Bet title (used for both event and market question).
            start_date: When the bet starts (ISO 8601).
            end_date: When the bet ends (ISO 8601).
            image_url: Banner image URL.
            resolution_criteria: How the outcome will be determined.
            category: Category (e.g., Sports, Politics).
            tags: Searchable tags.
            description: Additional context.

        Returns:
            Dict with event and market data.
        """
        self._require_auth()
        mutation = """
        mutation($input: CreateUserBetInput!) {
            createUserBet(input: $input) {
                event {
                    id
                    slug
                    title
                }
                market {
                    id
                    slug
                    question
                    outcomes {
                        id
                        label
                        tokenId
                    }
                }
            }
        }
        """
        input_data: dict = {
            "title": title,
            "startDate": start_date,
            "endDate": end_date,
            "imageUrl": image_url,
            "resolutionCriteria": resolution_criteria,
            "category": category,
            "tags": tags or [],
        }
        if description is not None:
            input_data["description"] = description
        data = self.graphql.mutate(mutation, {"input": input_data})
        return data["createUserBet"]

    # ==================== Subscription Methods ====================

    async def connect_websocket(self) -> None:
        """
        Connect to WebSocket for real-time subscriptions.

        This establishes a WebSocket connection using wallet-based authentication.
        Must be called before using subscription methods.

        Raises:
            WebSocketError: If connection fails
        """
        self._require_auth()
        if self._ws_client is None:
            self._ws_client = GraphQLWebSocketClient(
                ws_url=self.ws_url,
                account=self.order_builder.account,
                chain_id=self.chain_id,
                graphql_client=self.graphql,
            )

        if not self._ws_client.connected:
            await self._ws_client.connect()
            self._subscription_manager = SubscriptionManager(self._ws_client)

    async def close_websocket(self) -> None:
        """
        Close WebSocket connection.

        Call this when done with subscriptions to clean up resources.
        """
        if self._ws_client is not None:
            await self._ws_client.close()
            self._ws_client = None
            self._subscription_manager = None

    @property
    def subscriptions(self) -> SubscriptionManager:
        """
        Get subscription manager for direct subscription access.

        Returns:
            SubscriptionManager instance

        Raises:
            RuntimeError: If WebSocket not connected
        """
        if self._subscription_manager is None:
            raise RuntimeError(
                "WebSocket not connected. Call connect_websocket() first."
            )
        return self._subscription_manager

    async def subscribe_to_order_updates(self) -> AsyncIterator[OrderUpdate]:
        """
        Subscribe to authenticated user's order updates.

        Automatically connects to WebSocket if not already connected.

        Yields:
            OrderUpdate objects for each order change

        Example:
            async for update in client.subscribe_to_order_updates():
                print(f"[{update.type}] Order {update.order.id}: {update.order.status}")
        """
        await self.connect_websocket()
        async for update in self.subscriptions.my_order_updates():
            yield update

    async def subscribe_to_position_updates(self) -> AsyncIterator[PositionUpdate]:
        """
        Subscribe to authenticated user's position updates.

        Automatically connects to WebSocket if not already connected.

        Yields:
            PositionUpdate objects for each position change

        Example:
            async for update in client.subscribe_to_position_updates():
                print(f"[{update.type}] Position {update.position.id}: {update.position.shares} shares")
        """
        await self.connect_websocket()
        async for update in self.subscriptions.my_position_updates():
            yield update

    async def subscribe_to_orderbook(
        self, market_id: str, outcome_id: str
    ) -> AsyncIterator[dict]:
        """Subscribe to real-time order book updates.

        Args:
            market_id: Market UUID.
            outcome_id: Outcome UUID.

        Yields:
            Dicts with type (SNAPSHOT/UPDATE), marketId, outcomeId,
            orderBook (bids/asks), timestamp, sequence.
        """
        sub = """
        subscription($marketId: ID!, $outcomeId: ID!) {
            orderBookUpdates(marketId: $marketId, outcomeId: $outcomeId) {
                type
                marketId
                outcomeId
                orderBook {
                    outcome { id label tokenId }
                    bids { price shares }
                    asks { price shares }
                }
                timestamp
                sequence
            }
        }
        """
        await self.connect_websocket()
        async for payload in self._ws_client.subscribe(
            sub, {"marketId": market_id, "outcomeId": outcome_id}
        ):
            data = payload.get("data", {}).get("orderBookUpdates")
            if data:
                yield data

    async def subscribe_to_trades(self, market_id: str) -> AsyncIterator[dict]:
        """Subscribe to real-time trade executions in a market.

        Args:
            market_id: Market UUID.

        Yields:
            Dicts with trade data (id, price, shares, executedAt, etc.).
        """
        sub = """
        subscription($marketId: ID!) {
            tradeStream(marketId: $marketId) {
                id
                marketId
                outcomeId
                price
                shares
                executedAt
                txHash
            }
        }
        """
        await self.connect_websocket()
        async for payload in self._ws_client.subscribe(
            sub, {"marketId": market_id}
        ):
            data = payload.get("data", {}).get("tradeStream")
            if data:
                yield data

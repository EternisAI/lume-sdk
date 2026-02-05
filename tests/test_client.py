"""Tests for LumeClient GraphQL methods using mocked responses."""

from unittest.mock import MagicMock, patch

import pytest

from lume.client import LumeClient
from lume.types import Event, Market, Order, OrderBook, OrderBookLevel, Outcome


TEST_KEY = "0x" + "a" * 64


def _make_client():
    """Create a LumeClient with mocked GraphQL."""
    with patch("lume.client.AuthenticatedGraphQLClient") as MockGQL:
        mock_gql = MagicMock()
        MockGQL.return_value = mock_gql
        with patch.object(LumeClient, "_fetch_proxy_wallet", return_value="0xProxy"):
            client = LumeClient(private_key=TEST_KEY)
    client.graphql = mock_gql
    return client


class TestGetMe:
    def test_returns_user_dict(self):
        client = _make_client()
        expected = {
            "id": "u1",
            "address": "0xAddr",
            "username": "alice",
            "proxyWalletAddress": "0xProxy",
            "eoaWalletAddress": "0xEoa",
            "karma": 42,
            "totalVolume": "1000",
            "totalTrades": 5,
        }
        client.graphql.query.return_value = {"me": expected}
        result = client.get_me()
        assert result == expected
        client.graphql.query.assert_called_once()


class TestGetBalance:
    def test_returns_balance_dict(self):
        client = _make_client()
        expected = {
            "userId": "u1",
            "balance": "10000000",
            "locked": "3000000",
            "available": "7000000",
            "lifetimeDeposits": "50000000",
            "lifetimeWithdrawals": "0",
            "createdAt": "2025-01-01T00:00:00Z",
            "updatedAt": "2025-01-01T00:00:00Z",
        }
        client.graphql.query.return_value = {"myBalance": expected}
        result = client.get_balance()
        assert result == expected


class TestUpdateProxyWallet:
    def test_returns_true(self):
        client = _make_client()
        client.graphql.mutate.return_value = {"updateProxyWallet": True}
        assert client.update_proxy_wallet() is True
        client.graphql.mutate.assert_called_once()


class TestGetEvent:
    def test_returns_event_dict(self):
        client = _make_client()
        expected = {
            "id": "e1",
            "slug": "test-event",
            "title": "Test Event",
            "startDate": "2025-01-01",
            "imageUrl": "https://img.example.com/1.png",
            "volume": "5000",
            "category": "Sports",
            "resolutionCriteria": "If team wins",
            "isNegRisk": False,
            "isFeatured": True,
            "deadline": "2025-12-31",
            "markets": [],
        }
        client.graphql.query.return_value = {"event": expected}
        result = client.get_event("e1")
        assert result == expected
        call_args = client.graphql.query.call_args
        assert call_args[0][1] == {"id": "e1"}


class TestGetEventBySlug:
    def test_returns_event_dict(self):
        client = _make_client()
        expected = {
            "id": "e1",
            "slug": "test-event",
            "title": "Test Event",
            "startDate": "2025-01-01",
            "imageUrl": None,
            "volume": "0",
            "category": "Politics",
            "resolutionCriteria": None,
            "isNegRisk": False,
            "isFeatured": False,
            "deadline": None,
            "markets": [],
        }
        client.graphql.query.return_value = {"eventBySlug": expected}
        result = client.get_event_by_slug("test-event")
        assert result == expected
        call_args = client.graphql.query.call_args
        assert call_args[0][1] == {"slug": "test-event"}


class TestGetAllEvents:
    def test_returns_event_objects(self):
        client = _make_client()
        client.graphql.query.return_value = {
            "events": {
                "events": [
                    {
                        "id": "e1",
                        "slug": "evt-1",
                        "title": "Event One",
                        "resolutionCriteria": "criteria",
                        "startDate": "2025-01-01",
                        "imageUrl": None,
                        "volume": "100",
                        "category": "Crypto",
                        "isNegRisk": False,
                        "isFeatured": False,
                        "deadline": None,
                        "concludedAt": None,
                        "markets": [
                            {
                                "id": "m1",
                                "slug": "mkt-1",
                                "question": "Will it?",
                                "status": "ACTIVE",
                                "volume": "50",
                                "outcomes": [
                                    {"id": "o1", "label": "YES", "tokenId": "t1"},
                                    {"id": "o2", "label": "NO", "tokenId": "t2"},
                                ],
                            }
                        ],
                    }
                ]
            }
        }
        result = client.get_all_events(first=10, after=None, category="Crypto")
        assert len(result) == 1
        assert isinstance(result[0], Event)
        assert result[0].id == "e1"
        assert result[0].title == "Event One"
        assert len(result[0].markets) == 1
        assert isinstance(result[0].markets[0], Market)
        assert len(result[0].markets[0].outcomes) == 2

    def test_passes_all_filter_params(self):
        client = _make_client()
        client.graphql.query.return_value = {"events": {"events": []}}
        client.get_all_events(
            first=5, after="cursor1", category="Sports", tags=["nba"], status="ACTIVE"
        )
        call_args = client.graphql.query.call_args
        variables = call_args[0][1]
        assert variables["first"] == 5
        assert variables["after"] == "cursor1"
        assert variables["category"] == "Sports"
        assert variables["tags"] == ["nba"]
        assert variables["status"] == "ACTIVE"


class TestGetAllMarkets:
    def test_returns_market_objects(self):
        client = _make_client()
        client.graphql.query.return_value = {
            "markets": [
                {
                    "id": "m1",
                    "slug": "mkt-1",
                    "question": "Question?",
                    "outcomes": [
                        {"id": "o1", "label": "YES", "tokenId": "t1"},
                    ],
                }
            ]
        }
        result = client.get_all_markets()
        assert len(result) == 1
        assert isinstance(result[0], Market)
        assert result[0].id == "m1"
        assert result[0].question == "Question?"
        assert len(result[0].outcomes) == 1

    def test_passes_filter_params(self):
        client = _make_client()
        client.graphql.query.return_value = {"markets": []}
        client.get_all_markets(event_id="e1", status="ACTIVE")
        call_args = client.graphql.query.call_args
        variables = call_args[0][1]
        assert variables["eventId"] == "e1"
        assert variables["status"] == "ACTIVE"


class TestGetMarket:
    def test_returns_market_object(self):
        client = _make_client()
        client.graphql.query.return_value = {
            "market": {
                "id": "m1",
                "conditionId": "cond1",
                "outcomes": [
                    {"id": "o1", "label": "YES", "tokenId": "t1"},
                    {"id": "o2", "label": "NO", "tokenId": "t2"},
                ],
                "event": {"isNegRisk": True},
            }
        }
        result = client.get_market("m1")
        assert isinstance(result, Market)
        assert result.id == "m1"
        assert result.condition_id == "cond1"
        assert result.is_neg_risk is True
        assert len(result.outcomes) == 2
        assert result.outcomes[0].label == "YES"

    def test_handles_no_event(self):
        client = _make_client()
        client.graphql.query.return_value = {
            "market": {
                "id": "m1",
                "conditionId": None,
                "outcomes": [{"id": "o1", "label": "YES", "tokenId": "t1"}],
                "event": None,
            }
        }
        result = client.get_market("m1")
        assert result.is_neg_risk is None


class TestGetOrder:
    def test_returns_order_object(self):
        client = _make_client()
        client.graphql.query.return_value = {
            "order": {
                "id": "ord1",
                "marketId": "m1",
                "outcomeId": "o1",
                "userId": "u1",
                "side": "BUY",
                "type": "LIMIT",
                "status": "OPEN",
                "timeInForce": "GTC",
                "price": "500000",
                "shares": "10000000",
                "filledShares": "0",
                "collateralLocked": "5000000",
                "feeAmount": "100",
                "eoaWallet": "0x1234",
                "createdAt": "2025-01-01T00:00:00Z",
                "updatedAt": "2025-01-01T00:00:00Z",
                "expiresAt": "2025-01-08T00:00:00Z",
            }
        }
        result = client.get_order("ord1")
        assert isinstance(result, Order)
        assert result.id == "ord1"
        assert result.side == "BUY"
        assert result.status == "OPEN"
        assert result.fee_amount == "100"

    def test_default_fee_amount(self):
        client = _make_client()
        client.graphql.query.return_value = {
            "order": {
                "id": "ord1",
                "marketId": "m1",
                "outcomeId": "o1",
                "userId": "u1",
                "side": "SELL",
                "type": "LIMIT",
                "status": "FILLED",
                "timeInForce": "GTC",
                "price": "700000",
                "shares": "5000000",
                "filledShares": "5000000",
                "collateralLocked": "0",
                "eoaWallet": "0x1234",
                "createdAt": "2025-01-01T00:00:00Z",
                "updatedAt": "2025-01-02T00:00:00Z",
                "expiresAt": "2025-01-08T00:00:00Z",
            }
        }
        result = client.get_order("ord1")
        assert result.fee_amount == "0"


class TestCancelOrder:
    def test_returns_cancel_response(self):
        client = _make_client()
        expected = {"id": "ord1", "status": "CANCELLED"}
        client.graphql.mutate.return_value = {"cancelOrder": expected}
        result = client.cancel_order("ord1")
        assert result == expected
        call_args = client.graphql.mutate.call_args
        variables = call_args[0][1]
        assert variables == {"orderId": "ord1"}


class TestCancelMyOrdersByMarket:
    def test_returns_cancelled_orders(self):
        client = _make_client()
        expected = {
            "cancelledOrders": [
                {"id": "ord1", "status": "CANCELLED"},
                {"id": "ord2", "status": "CANCELLED"},
            ],
            "cancelledCount": 2,
        }
        client.graphql.mutate.return_value = {"cancelMyOrdersByMarket": expected}
        result = client.cancel_my_orders_by_market("m1")
        assert result == expected
        call_args = client.graphql.mutate.call_args
        variables = call_args[0][1]
        assert variables == {"marketId": "m1"}


class TestCancelMyOrdersByEvent:
    def test_returns_cancelled_orders(self):
        client = _make_client()
        expected = {
            "cancelledOrders": [{"id": "ord1", "status": "CANCELLED"}],
            "cancelledCount": 1,
        }
        client.graphql.mutate.return_value = {"cancelMyOrdersByEvent": expected}
        result = client.cancel_my_orders_by_event("e1")
        assert result == expected
        call_args = client.graphql.mutate.call_args
        variables = call_args[0][1]
        assert variables == {"eventId": "e1"}


class TestGetMyOrders:
    def test_returns_orders_dict(self):
        client = _make_client()
        expected = {
            "orders": [
                {
                    "id": "ord1",
                    "marketId": "m1",
                    "outcomeId": "o1",
                    "userId": "u1",
                    "side": "BUY",
                    "type": "LIMIT",
                    "status": "OPEN",
                    "timeInForce": "GTC",
                    "price": "500000",
                    "shares": "10000000",
                    "filledShares": "0",
                    "collateralLocked": "5000000",
                    "eoaWallet": "0x1234",
                    "createdAt": "2025-01-01T00:00:00Z",
                    "updatedAt": "2025-01-01T00:00:00Z",
                    "expiresAt": "2025-01-08T00:00:00Z",
                    "settledShares": "0",
                }
            ],
            "pageInfo": {"hasNextPage": False, "endCursor": None},
            "totalCount": 1,
        }
        client.graphql.query.return_value = {"myOrders": expected}
        result = client.get_my_orders("m1")
        assert result == expected

    def test_passes_optional_params(self):
        client = _make_client()
        client.graphql.query.return_value = {
            "myOrders": {"orders": [], "pageInfo": {"hasNextPage": False, "endCursor": None}, "totalCount": 0}
        }
        client.get_my_orders("m1", status="FILLED", first=5, after="cursor1")
        call_args = client.graphql.query.call_args
        variables = call_args[0][1]
        assert variables["marketId"] == "m1"
        assert variables["status"] == "FILLED"
        assert variables["first"] == 5
        assert variables["after"] == "cursor1"


class TestGetMyPositions:
    def test_returns_positions_dict(self):
        client = _make_client()
        expected = {
            "positions": [
                {
                    "id": "pos1",
                    "marketId": "m1",
                    "userId": "u1",
                    "outcome": {"id": "o1", "label": "YES", "tokenId": "t1"},
                    "shares": "10000000",
                    "averagePrice": "500000",
                    "pnlRealized": "0",
                    "pnlUnrealized": "1000000",
                    "percentPnl": "20.0",
                    "initialValue": "5000000",
                    "currentValue": "6000000",
                    "createdAt": "2025-01-01T00:00:00Z",
                    "updatedAt": "2025-01-02T00:00:00Z",
                }
            ],
            "pageInfo": {"hasNextPage": False, "endCursor": None},
            "totalCount": 1,
        }
        client.graphql.query.return_value = {"myPositions": expected}
        result = client.get_my_positions("m1")
        assert result == expected

    def test_passes_pagination_params(self):
        client = _make_client()
        client.graphql.query.return_value = {
            "myPositions": {"positions": [], "pageInfo": {"hasNextPage": False, "endCursor": None}, "totalCount": 0}
        }
        client.get_my_positions("m1", first=10, after="cursor1")
        call_args = client.graphql.query.call_args
        variables = call_args[0][1]
        assert variables["marketId"] == "m1"
        assert variables["first"] == 10
        assert variables["after"] == "cursor1"


class TestGetPriceHistory:
    def test_returns_candles_list(self):
        client = _make_client()
        expected = [
            {
                "marketId": "m1",
                "timestamp": "2025-01-01T00:00:00Z",
                "interval": "ONE_HOUR",
                "open": "500000",
                "high": "600000",
                "low": "450000",
                "close": "550000",
                "volume": "100000000",
                "trades": 42,
            }
        ]
        client.graphql.query.return_value = {"priceHistory": expected}
        result = client.get_price_history(
            market_id="m1",
            outcome_id="o1",
            interval="ONE_HOUR",
            start_date="2025-01-01T00:00:00Z",
            end_date="2025-01-02T00:00:00Z",
        )
        assert result == expected
        call_args = client.graphql.query.call_args
        variables = call_args[0][1]
        assert variables["marketId"] == "m1"
        assert variables["outcomeId"] == "o1"
        assert variables["interval"] == "ONE_HOUR"
        assert variables["startDate"] == "2025-01-01T00:00:00Z"
        assert variables["endDate"] == "2025-01-02T00:00:00Z"


class TestGetTrades:
    def test_returns_trades_dict(self):
        client = _make_client()
        expected = {
            "trades": [
                {
                    "id": "tr1",
                    "marketId": "m1",
                    "outcomeId": "o1",
                    "buyerOrderId": "ord1",
                    "sellerOrderId": "ord2",
                    "buyerUserId": "u1",
                    "sellerUserId": "u2",
                    "price": "500000",
                    "shares": "10000000",
                    "executedAt": "2025-01-01T12:00:00Z",
                    "txHash": "0xabc",
                }
            ],
            "pageInfo": {"hasNextPage": False, "endCursor": None},
            "totalCount": 1,
        }
        client.graphql.query.return_value = {"trades": expected}
        result = client.get_trades("m1")
        assert result == expected

    def test_passes_optional_params(self):
        client = _make_client()
        client.graphql.query.return_value = {
            "trades": {"trades": [], "pageInfo": {"hasNextPage": False, "endCursor": None}, "totalCount": 0}
        }
        client.get_trades("m1", outcome_id="o1", first=50, after="cursor1")
        call_args = client.graphql.query.call_args
        variables = call_args[0][1]
        assert variables["marketId"] == "m1"
        assert variables["outcomeId"] == "o1"
        assert variables["first"] == 50
        assert variables["after"] == "cursor1"


class TestGetLeaderboard:
    def test_returns_leaderboard_dict(self):
        client = _make_client()
        expected = {
            "nodes": [
                {
                    "rank": 1,
                    "volume": "999999",
                    "user": {"id": "u1", "username": "whale", "address": "0x1"},
                }
            ],
            "pageInfo": {"hasNextPage": False, "endCursor": None},
        }
        client.graphql.query.return_value = {"leaderboard": expected}
        result = client.get_leaderboard()
        assert result == expected

    def test_passes_params(self):
        client = _make_client()
        client.graphql.query.return_value = {
            "leaderboard": {"nodes": [], "pageInfo": {"hasNextPage": False, "endCursor": None}}
        }
        client.get_leaderboard(first=10, after="cursor1", time_range="DAY_7")
        call_args = client.graphql.query.call_args
        variables = call_args[0][1]
        assert variables["first"] == 10
        assert variables["after"] == "cursor1"
        assert variables["timeRange"] == "DAY_7"


class TestGetOrderbook:
    def test_returns_orderbook_object(self):
        client = _make_client()
        # First call: get_market (via _resolve_outcome)
        market_response = {
            "market": {
                "id": "m1",
                "conditionId": "cond1",
                "outcomes": [
                    {"id": "o1", "label": "YES", "tokenId": "t1"},
                    {"id": "o2", "label": "NO", "tokenId": "t2"},
                ],
                "event": {"isNegRisk": False},
            }
        }
        # Second call: the actual orderBook query
        orderbook_response = {
            "orderBook": {
                "outcome": {"id": "o1", "label": "YES", "tokenId": "t1"},
                "bids": [{"price": "490000", "shares": "5000000"}],
                "asks": [{"price": "510000", "shares": "3000000"}],
            }
        }
        client.graphql.query.side_effect = [market_response, orderbook_response]

        result = client.get_orderbook("m1", "YES")
        assert isinstance(result, OrderBook)
        assert result.outcome.label == "YES"
        assert len(result.bids) == 1
        assert len(result.asks) == 1
        assert isinstance(result.bids[0], OrderBookLevel)
        assert result.bids[0].price == "490000"

    def test_outcome_not_found_raises(self):
        client = _make_client()
        client.graphql.query.return_value = {
            "market": {
                "id": "m1",
                "conditionId": None,
                "outcomes": [
                    {"id": "o1", "label": "YES", "tokenId": "t1"},
                ],
                "event": None,
            }
        }
        with pytest.raises(ValueError, match="Outcome 'MAYBE' not found"):
            client.get_orderbook("m1", "MAYBE")


class TestCreateComment:
    def test_returns_comment_dict(self):
        client = _make_client()
        expected = {
            "id": "c1",
            "eventId": "e1",
            "content": "Great event!",
            "commentType": "GENERAL",
            "parentId": None,
            "upvotes": 0,
            "downvotes": 0,
            "createdAt": "2025-01-01T00:00:00Z",
        }
        client.graphql.mutate.return_value = {"createComment": expected}
        result = client.create_comment("e1", "Great event!")
        assert result == expected
        call_args = client.graphql.mutate.call_args
        input_data = call_args[0][1]["input"]
        assert input_data["eventId"] == "e1"
        assert input_data["content"] == "Great event!"
        assert input_data["commentType"] == "GENERAL"
        assert "parentId" not in input_data

    def test_with_parent_id(self):
        client = _make_client()
        client.graphql.mutate.return_value = {
            "createComment": {"id": "c2", "eventId": "e1", "content": "Reply", "commentType": "GENERAL", "parentId": "c1", "upvotes": 0, "downvotes": 0, "createdAt": "2025-01-01T00:00:00Z"}
        }
        client.create_comment("e1", "Reply", parent_id="c1")
        call_args = client.graphql.mutate.call_args
        input_data = call_args[0][1]["input"]
        assert input_data["parentId"] == "c1"


class TestUpdateComment:
    def test_returns_updated_comment(self):
        client = _make_client()
        expected = {"id": "c1", "content": "Updated text", "updatedAt": "2025-01-02T00:00:00Z"}
        client.graphql.mutate.return_value = {"updateComment": expected}
        result = client.update_comment("c1", "Updated text")
        assert result == expected
        call_args = client.graphql.mutate.call_args
        input_data = call_args[0][1]["input"]
        assert input_data["id"] == "c1"
        assert input_data["content"] == "Updated text"


class TestDeleteComment:
    def test_returns_true(self):
        client = _make_client()
        client.graphql.mutate.return_value = {"deleteComment": True}
        result = client.delete_comment("c1")
        assert result is True
        call_args = client.graphql.mutate.call_args
        variables = call_args[0][1]
        assert variables == {"id": "c1"}


class TestVoteComment:
    def test_returns_vote_result(self):
        client = _make_client()
        expected = {"id": "c1", "upvotes": 1, "downvotes": 0, "myVote": "UP"}
        client.graphql.mutate.return_value = {"voteComment": expected}
        result = client.vote_comment("c1", "UP")
        assert result == expected
        call_args = client.graphql.mutate.call_args
        variables = call_args[0][1]
        assert variables == {"commentId": "c1", "vote": "UP"}

    def test_downvote(self):
        client = _make_client()
        expected = {"id": "c1", "upvotes": 0, "downvotes": 1, "myVote": "DOWN"}
        client.graphql.mutate.return_value = {"voteComment": expected}
        result = client.vote_comment("c1", "DOWN")
        assert result == expected

    def test_remove_vote(self):
        client = _make_client()
        expected = {"id": "c1", "upvotes": 0, "downvotes": 0, "myVote": "NONE"}
        client.graphql.mutate.return_value = {"voteComment": expected}
        result = client.vote_comment("c1", "NONE")
        assert result["myVote"] == "NONE"

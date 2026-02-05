---
name: lume-trading
description: >
  Trade on Lume prediction markets. Browse events and markets,
  place buy/sell orders, manage positions, check balances, view
  price charts, and participate in discussions. Use when the user
  wants to trade predictions, check market prices, manage a
  prediction market portfolio, or interact with the Lume platform.
license: MIT
metadata:
  author: EternisAI
  version: "0.1.0"
---

# Lume Trading Skill

## Overview

Lume is a prediction market platform on the Monad blockchain. Users trade binary
and categorical outcome shares (e.g., YES/NO) whose prices reflect the
crowd-estimated probability of real-world events. Orders are matched off-chain
for speed; settlement and position custody happen on-chain via Gnosis Safe
wallets and the Conditional Token Framework (CTF).

This skill gives an AI agent everything it needs to:

- Browse live events and markets
- Read order books and price history
- Place, cancel, and monitor limit orders
- Track positions and collateral balance
- Post and vote on discussion comments
- Create user bets (new events)
- Subscribe to real-time order and position updates

The Python SDK package is called `lume`.

## Setup

### Install

```bash
pip install git+https://github.com/EternisAI/lume.git
```

### Initialize the client

```python
import os
from lume import LumeClient

client = LumeClient(private_key=os.environ["PRIVATE_KEY"])
```

The client auto-detects the environment from `LUME_ENV` (`dev` or `prod`,
defaults to `dev`). You can override individual settings with environment
variables: `LUME_API_URL`, `LUME_CHAIN_ID`, `LUME_CTF_EXCHANGE_ADDRESS`,
`LUME_NEGRISK_EXCHANGE_ADDRESS`, `LUME_FEE_RATE_BPS`.

### Generate a new wallet (if needed)

```python
from lume import generate_wallet

private_key, address = generate_wallet()
print(f"Address: {address}")
# Save private_key securely
```

## Key Concepts

### Price format: 1e6 atomic units

All prices and amounts returned by the API are in **atomic units** with 6
decimal places. `500000` means `$0.50`. Use the helper functions:

```python
from lume import to_atomic, from_atomic

to_atomic(0.50)        # -> 500000
from_atomic(500000)    # -> Decimal('0.500000')
```

When creating `OrderArgs`, use **human-readable decimals** for `price` and
`size`. The SDK converts internally.

### Two wallet types

| Wallet | Purpose |
|--------|---------|
| **EOA** (Externally Owned Account) | Your private key signs orders and transactions |
| **Proxy / Safe wallet** | On-chain Gnosis Safe derived from your EOA; holds collateral and conditional tokens |

The proxy wallet address is auto-fetched on client init. If it does not exist
yet, call `client.update_proxy_wallet()`.

### Off-chain vs on-chain

| Operation | Layer |
|-----------|-------|
| Place/cancel orders, match trades | Off-chain (fast, no gas) |
| Deposit/withdraw USDC, split/merge/redeem positions | On-chain (requires gas, uses SafeExecutor) |

## Funding Your Account

Before trading, your account needs collateral (USDC). On the dev environment
(Monad Testnet), you can mint test USDC and deposit it:

```python
from lume import SafeWalletManager, SafeExecutor, USDC_ADDRESS

# 1. Deploy Safe wallet (one-time)
mgr = SafeWalletManager(private_key=private_key, rpc_url="https://rpc.monad.xyz")
safe_address = mgr.create_safe_wallet()

# 2. Deposit USDC from EOA into Safe
executor = SafeExecutor(
    private_key=private_key,
    safe_address=safe_address,
    rpc_url="https://rpc.monad.xyz",
)
executor.deposit_funds(token_address=USDC_ADDRESS, amount=10_000_000)  # 10 USDC

# 3. Register proxy wallet with the platform
client.update_proxy_wallet()

# 4. Verify
balance = client.get_balance()
print(f"Available: {balance['available']}")
```

In production, deposits are processed through the Lume web app via the Meld
payment provider.

## Common Tasks

### Browse markets

```python
# List active events
events = client.get_all_events(first=10, status="ACTIVE")
for e in events:
    print(f"{e.title} [{e.category}] - {len(e.markets)} market(s)")

# Get a single event with full market + outcome details
event = client.get_event(event_id="<EVENT_UUID>")
for m in event["markets"]:
    print(f"  {m['question']}")
    for o in m["outcomes"]:
        print(f"    {o['label']}: best bid {o['bestBid']}, best ask {o['bestAsk']}")
```

### Check prices and order book

```python
from lume import from_atomic

# Single outcome order book
book = client.get_orderbook(market_id="<MARKET_UUID>", outcome="YES")
if book.best_bid:
    print(f"Best bid: ${from_atomic(int(book.best_bid.price))}")
if book.best_ask:
    print(f"Best ask: ${from_atomic(int(book.best_ask.price))}")
if book.spread is not None:
    print(f"Spread:   ${book.spread}")

# All outcomes at once
books = client.get_orderbooks(market_id="<MARKET_UUID>")
for b in books:
    print(f"{b.outcome.label}: mid={b.mid_price}")
```

### Place an order

```python
from lume import OrderArgs, OrderSide

order_args = OrderArgs(
    market_id="<MARKET_UUID>",
    side=OrderSide.BUY,
    outcome="YES",       # outcome label, case-insensitive
    price=0.55,          # human-readable decimal
    size=100.0,          # number of shares
)

response = client.create_and_place_order(order_args)
print(f"Order placed: {response['id']}")
```

To sell shares you own:

```python
sell_args = OrderArgs(
    market_id="<MARKET_UUID>",
    side=OrderSide.SELL,
    outcome="YES",
    price=0.60,
    size=50.0,
)
client.create_and_place_order(sell_args)
```

### Check positions and balance

```python
# Collateral balance
balance = client.get_balance()
print(f"Available: {balance['available']}")
print(f"Locked:    {balance['locked']}")

# Positions in a market
positions = client.get_my_positions(market_id="<MARKET_UUID>")
for p in positions["positions"]:
    print(f"{p['outcome']['label']}: {p['shares']} shares, PnL {p['pnlUnrealized']}")
```

### Cancel orders

```python
# Cancel a single order
client.cancel_order(order_id="<ORDER_UUID>")

# Cancel all open orders in a market
result = client.cancel_my_orders_by_market(market_id="<MARKET_UUID>")
print(f"Cancelled {result['cancelledCount']} order(s)")

# Cancel all open orders in an event (all markets)
client.cancel_my_orders_by_event(event_id="<EVENT_UUID>")
```

### View trade history

```python
trades = client.get_trades(market_id="<MARKET_UUID>", first=20)
for t in trades["trades"]:
    print(f"Price: {t['price']}, Shares: {t['shares']}, At: {t['executedAt']}")
```

### Post a comment

```python
comment = client.create_comment(
    event_id="<EVENT_UUID>",
    content="I think YES is underpriced given recent polling data.",
    comment_type="REASONING",
)
print(f"Comment ID: {comment['id']}")
```

### Create a user bet

```python
result = client.create_user_bet(
    title="Will it rain in SF on July 4th?",
    start_date="2026-07-01T00:00:00Z",
    end_date="2026-07-05T00:00:00Z",
    image_url="https://example.com/rain.jpg",
    resolution_criteria="Resolved YES if measurable rainfall recorded at SFO.",
    category="Weather",
    tags=["san-francisco", "weather"],
)
print(f"Event: {result['event']['id']}")
print(f"Market: {result['market']['id']}")
```

## On-chain Operations

For deposit, withdrawal, and direct on-chain position management, use
`SafeWalletManager` and `SafeExecutor`:

```python
from lume import SafeWalletManager, SafeExecutor, USDC_ADDRESS

# Deploy or verify Safe wallet
mgr = SafeWalletManager(private_key=private_key, rpc_url="https://rpc.monad.xyz")
safe_address = mgr.create_safe_wallet()

# Deposit USDC from EOA into Safe
executor = SafeExecutor(
    private_key=private_key,
    safe_address=safe_address,
    rpc_url="https://rpc.monad.xyz",
)
executor.deposit_funds(token_address=USDC_ADDRESS, amount=10_000_000)  # 10 USDC

# Withdraw USDC from Safe back to EOA
executor.withdraw_funds(
    token_address=USDC_ADDRESS,
    to_address=client.eoa_address,
    amount=5_000_000,
)

# Split collateral into YES/NO tokens
executor.split_position(
    collateral_token=USDC_ADDRESS,
    condition_id="0x<condition_id_hex>",
    amount=1_000_000,
)

# Merge YES/NO tokens back into collateral
executor.merge_positions(
    collateral_token=USDC_ADDRESS,
    condition_id="0x<condition_id_hex>",
    amount=1_000_000,
)

# Redeem winning positions after resolution
executor.redeem_positions(
    collateral_token=USDC_ADDRESS,
    condition_id="0x<condition_id_hex>",
)
```

## Important Notes

### Error handling

All SDK methods raise typed exceptions. Always wrap calls in try/except:

```python
from lume import GraphQLError, WebSocketError

try:
    client.create_and_place_order(order_args)
except GraphQLError as e:
    print(f"API error: {e}")
except ValueError as e:
    print(f"Invalid input: {e}")  # e.g. outcome label not found
```

The full exception hierarchy:

```
LumeError
  GraphQLError          - API request failures, auth errors
  WebSocketError        - Subscription connection issues
  SafeError             - Base for on-chain errors
    SafeWalletError     - Safe deployment failures
    SafeExecutionError  - Safe transaction failures
    SafeNotDeployedError
    InsufficientBalanceError
    InsufficientAllowanceError
    MarketNotResolvedError
```

### Price precision

- `OrderArgs.price` accepts a human-readable float (e.g., `0.50`).
- API responses return atomic integers as strings (e.g., `"500000"`).
- Use `from_atomic(int(value))` to convert API values for display.
- Use `Order.price_decimal` and `OrderBookLevel.price_decimal` properties
  for convenience.

### Authentication

Authentication is automatic. The client signs a challenge with your private key
on every HTTP request and WebSocket connection. No API keys or tokens needed.

### Sell orders require share ownership

You must own conditional tokens (shares) to place a SELL order. To bet against
an outcome, BUY the opposite outcome instead.

## References

- [API_REFERENCE.md](references/API_REFERENCE.md) - Complete method signatures
- [EXAMPLES.md](references/EXAMPLES.md) - Copy-paste code snippets
- [TROUBLESHOOTING.md](references/TROUBLESHOOTING.md) - Common errors and fixes

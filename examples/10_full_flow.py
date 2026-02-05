"""End-to-end flow: init -> browse -> place order -> check -> cancel.

Demonstrates a complete trading lifecycle in a single script.

Usage:
    export PRIVATE_KEY="0x..."
    export MARKET_ID="<market-uuid>"    # optional; picks first active market
    python examples/10_full_flow.py
"""

import os

from lume import LumeClient, OrderArgs, OrderSide, from_atomic


def main():
    """Run a complete predict-and-manage cycle."""
    private_key = os.getenv("PRIVATE_KEY", "")
    market_id = os.getenv("MARKET_ID", "")

    if not private_key:
        raise ValueError("PRIVATE_KEY environment variable is required")

    # --- Step 1: Initialize client ---
    print("=== Step 1: Initialize client ===")
    client = LumeClient(private_key=private_key)
    print(f"  EOA      : {client.eoa_address}")
    print(f"  Proxy    : {client.proxy_wallet}")

    me = client.get_me()
    print(f"  Username : {me.get('username', '(not set)')}")

    # --- Step 2: Pick a market ---
    print("\n=== Step 2: Pick a market ===")
    if not market_id:
        events = client.get_all_events(first=3, status="ACTIVE")
        for ev in events:
            if ev.markets:
                market_id = ev.markets[0].id
                print(f"  Auto-selected market from '{ev.title}'")
                break
        if not market_id:
            print("  No active markets found. Set MARKET_ID manually.")
            return

    market = client.get_market(market_id)
    print(f"  Market ID : {market.id}")
    print(f"  Outcomes  : {[o.label for o in market.outcomes]}")

    # --- Step 3: Check balance ---
    print("\n=== Step 3: Check balance ===")
    bal = client.get_balance()
    available = from_atomic(int(bal.get("available", "0")))
    print(f"  Available : ${available}")

    # --- Step 4: Place a buy order ---
    print("\n=== Step 4: Place a buy order ===")
    if not market.outcomes:
        print("  Market has no outcomes. Cannot place order.")
        return
    outcome_label = market.outcomes[0].label
    order_args = OrderArgs(
        market_id=market_id,
        side=OrderSide.BUY,
        outcome=outcome_label,
        price=0.50,
        size=10.0,
    )
    order_args.print_order()

    response = client.create_and_place_order(order_args)
    order_id = response["id"]
    print(f"  Order placed! ID: {order_id}")

    # --- Step 5: Check order status ---
    print("\n=== Step 5: Check order status ===")
    order = client.get_order(order_id)
    print(f"  Status  : {order.status}")
    print(f"  Price   : ${order.price_decimal}")
    print(f"  Shares  : {order.shares_decimal}")
    print(f"  Filled  : {order.fill_percentage:.1f}%")

    # --- Step 6: Cancel the order ---
    print("\n=== Step 6: Cancel order ===")
    cancel = client.cancel_order(order_id)
    print(f"  Order {cancel['id']} -> {cancel['status']}")

    # --- Step 7: Final balance ---
    print("\n=== Step 7: Final balance ===")
    bal = client.get_balance()
    print(f"  Available : ${from_atomic(int(bal.get('available', '0')))}")

    print("\nFull flow complete.")


if __name__ == "__main__":
    main()

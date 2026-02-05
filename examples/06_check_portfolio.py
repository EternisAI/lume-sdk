"""Check portfolio: balance and positions.

Displays account balance and positions for a given market.

Usage:
    export PRIVATE_KEY="0x..."
    export MARKET_ID="<market-uuid>"    # optional
    python examples/06_check_portfolio.py
"""

import os

from lume import LumeClient, from_atomic


def main():
    """Show balance and positions."""
    private_key = os.getenv("PRIVATE_KEY", "")
    market_id = os.getenv("MARKET_ID", "")

    if not private_key:
        raise ValueError("PRIVATE_KEY environment variable is required")

    client = LumeClient(private_key=private_key)

    # Balance
    print("Account balance")
    bal = client.get_balance()
    for key in ("balance", "locked", "available",
                "lifetimeDeposits", "lifetimeWithdrawals"):
        value = bal.get(key, "0")
        human = from_atomic(int(value)) if value else 0
        print(f"  {key:<22s}: {human}")

    # Positions
    if not market_id:
        print("\nSet MARKET_ID to see positions for a specific market.")
        return

    print(f"\nPositions for market {market_id}")
    result = client.get_my_positions(market_id=market_id)
    positions = result.get("positions", [])
    print(f"Found {result.get('totalCount', 0)} position(s)\n")

    for pos in positions:
        outcome = pos.get("outcome", {})
        shares = from_atomic(int(pos["shares"]))
        avg_price = from_atomic(int(pos["averagePrice"]))
        pnl_r = from_atomic(int(pos.get("pnlRealized", "0")))
        pnl_u = from_atomic(int(pos.get("pnlUnrealized", "0")))
        pct = pos.get("percentPnl", "0")

        print(f"  {outcome.get('label', '?')}")
        print(f"    Shares        : {shares}")
        print(f"    Avg price     : ${avg_price}")
        print(f"    PnL realized  : ${pnl_r}")
        print(f"    PnL unrealized: ${pnl_u}")
        print(f"    PnL %         : {pct}%")
        print()


if __name__ == "__main__":
    main()

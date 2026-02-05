"""Fetch and display OHLCV price candles.

Retrieves hourly price history for a market outcome and prints
the candles in a simple table.

Usage:
    export PRIVATE_KEY="0x..."
    export MARKET_ID="<market-uuid>"
    export OUTCOME_ID="<outcome-uuid>"  # optional, uses first outcome
    python examples/07_price_history.py
"""

import os
from datetime import datetime, timedelta, timezone

from lume import LumeClient, from_atomic


def main():
    """Fetch hourly candles for the last 24 hours."""
    private_key = os.getenv("PRIVATE_KEY", "")
    market_id = os.getenv("MARKET_ID", "")
    outcome_id = os.getenv("OUTCOME_ID", "")

    if not private_key:
        raise ValueError("PRIVATE_KEY environment variable is required")
    if not market_id:
        raise ValueError("MARKET_ID environment variable is required")

    client = LumeClient(private_key=private_key)

    # Resolve outcome ID if not supplied
    if not outcome_id:
        market = client.get_market(market_id)
        if not market.outcomes:
            print("Market has no outcomes.")
            return
        outcome_id = market.outcomes[0].id
        print(f"Using outcome: {market.outcomes[0].label} ({outcome_id})")

    # Time range: last 24 hours
    end = datetime.now(timezone.utc)
    start = end - timedelta(hours=24)

    print(f"\nFetching ONE_HOUR candles from {start:%Y-%m-%d %H:%M} "
          f"to {end:%Y-%m-%d %H:%M} UTC\n")

    candles = client.get_price_history(
        market_id=market_id,
        outcome_id=outcome_id,
        interval="ONE_HOUR",
        start_date=start.isoformat(),
        end_date=end.isoformat(),
    )

    if not candles:
        print("No candle data returned.")
        return

    # Print table
    header = f"{'Timestamp':<22s} {'Open':>8s} {'High':>8s} {'Low':>8s} {'Close':>8s} {'Volume':>10s} {'Trades':>6s}"
    print(header)
    print("-" * len(header))

    for c in candles:
        ts = c.get("timestamp", "")[:19].replace("T", " ")
        o = from_atomic(int(c["open"]))
        h = from_atomic(int(c["high"]))
        lo = from_atomic(int(c["low"]))
        cl = from_atomic(int(c["close"]))
        vol = from_atomic(int(c.get("volume", "0")))
        trades = c.get("trades", 0)
        print(f"{ts:<22s} {o:>8.4f} {h:>8.4f} {lo:>8.4f} {cl:>8.4f} {vol:>10.2f} {trades:>6}")

    print(f"\n{len(candles)} candle(s) returned.")


if __name__ == "__main__":
    main()

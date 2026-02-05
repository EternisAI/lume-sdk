"""Display the top traders on the leaderboard.

Usage:
    export PRIVATE_KEY="0x..."
    python examples/09_leaderboard.py
"""

import os

from lume import LumeClient, from_atomic


def main():
    """Fetch and display the trading volume leaderboard."""
    private_key = os.getenv("PRIVATE_KEY", "")
    if not private_key:
        raise ValueError("PRIVATE_KEY environment variable is required")

    client = LumeClient(private_key=private_key)

    for time_range in ("HOUR_24", "DAY_7", "ALL_TIME"):
        print(f"\n--- Leaderboard: {time_range} ---\n")
        result = client.get_leaderboard(first=10, time_range=time_range)
        nodes = result.get("nodes", [])

        if not nodes:
            print("  (no entries)")
            continue

        header = f"  {'Rank':>4s}  {'Username':<20s}  {'Volume':>14s}"
        print(header)
        print("  " + "-" * (len(header) - 2))

        for entry in nodes:
            rank = entry.get("rank", "?")
            user = entry.get("user", {})
            name = user.get("username") or user.get("address", "?")[:10]
            volume = from_atomic(int(entry.get("volume", "0")))
            print(f"  {rank:>4}  {name:<20s}  ${volume:>13,.2f}")


if __name__ == "__main__":
    main()

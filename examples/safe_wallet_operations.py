#!/usr/bin/env python3
"""
Safe Wallet Operations - Full Flow
==================================

This example executes a full flow for Lume trading:
1. Create/get Safe wallet
2. Batch approve all required tokens
3. Deposit USDC into Safe
4. Split USDC into YES/NO tokens
5. Merge YES/NO tokens back to USDC
6. Withdraw USDC from Safe

SETUP
-----
1. Create .env file with:
   PRIVATE_KEY=0x...
   CONDITION_ID=0x...  (get from Lume market)

2. Run: python examples/safe_wallet_operations.py
"""

import os
import sys
from decimal import Decimal, ROUND_DOWN
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

# =============================================================================
# CONFIGURATION
# =============================================================================

PRIVATE_KEY = os.getenv("PRIVATE_KEY", "")
RPC_URL = os.getenv("RPC_URL", "https://testnet-rpc.monad.xyz")

# Condition ID for split/merge - get this from a Lume market
CONDITION_ID = os.getenv("CONDITION_ID", "")

# Amounts (in USDC with 6 decimals)
DEPOSIT_AMOUNT = 1.0  # 1 USDC
SPLIT_AMOUNT = 0.5    # 0.5 USDC to split
MERGE_AMOUNT = 0.25   # 0.25 USDC worth to merge
WITHDRAW_AMOUNT = 0.5 # 0.5 USDC to withdraw

# =============================================================================
# IMPORTS
# =============================================================================

from web3 import Web3

from lume_market_maker import (
    SafeWalletManager,
    SafeExecutor,
    SafeCall,
    Operation,
    SafeNotDeployedError,
    InsufficientBalanceError,
    CTF_ADDRESS,
    USDC_ADDRESS,
    CTF_EXCHANGE_ADDRESS,
    NEGRISK_ADAPTER_ADDRESS,
    NEGRISK_EXCHANGE_ADDRESS,
)
from lume_market_maker.constants import get_config_with_env_overrides


def print_section(title: str):
    print(f"\n{'=' * 60}")
    print(f" {title}")
    print(f"{'=' * 60}\n")


def to_atomic(amount: float | int | str | Decimal) -> int:
    """Convert USDC amount to atomic units (6 decimals) using Decimal arithmetic."""
    d = Decimal(str(amount))
    d = d.quantize(Decimal('0.000001'), rounding=ROUND_DOWN)
    return int(d * Decimal('1000000'))


def from_atomic(amount: int) -> Decimal:
    """Convert atomic units to USDC amount using Decimal arithmetic."""
    return Decimal(amount) / Decimal('1000000')


def main():
    # ==========================================================================
    # CHECK CONFIGURATION
    # ==========================================================================
    if not PRIVATE_KEY:
        print("ERROR: Set PRIVATE_KEY in .env file")
        sys.exit(1)

    private_key = PRIVATE_KEY if PRIVATE_KEY.startswith("0x") else f"0x{PRIVATE_KEY}"

    # Print config
    config = get_config_with_env_overrides()
    print_section("Configuration")
    print(f"Chain ID:              {config.chain_id}")
    print(f"RPC URL:               {RPC_URL}")
    print(f"CTF:                   {CTF_ADDRESS}")
    print(f"USDC:                  {USDC_ADDRESS}")
    print(f"CTF Exchange:          {CTF_EXCHANGE_ADDRESS}")
    print(f"NegRisk Exchange:      {NEGRISK_EXCHANGE_ADDRESS}")
    print(f"NegRisk Adapter:       {NEGRISK_ADAPTER_ADDRESS}")
    print(f"Condition ID:          {CONDITION_ID[:20] + '...' if CONDITION_ID else 'NOT SET'}")

    # ==========================================================================
    # STEP 1: Create/Get Safe Wallet
    # ==========================================================================
    print_section("Step 1: Safe Wallet")

    wallet_mgr = SafeWalletManager(
        private_key=private_key,
        rpc_url=RPC_URL,
    )

    print(f"EOA Address: {wallet_mgr.account.address}")

    safe_address = wallet_mgr.compute_safe_address()
    print(f"Safe Address: {safe_address}")

    is_deployed = wallet_mgr.is_safe_deployed(safe_address)
    print(f"Is Deployed: {is_deployed}")

    if not is_deployed:
        print("\nDeploying Safe wallet...")
        safe_address = wallet_mgr.create_safe_wallet()
        print(f"Deployed Safe at: {safe_address}")

    # Get Safe info
    info = wallet_mgr.get_safe_info(safe_address)
    print(f"\nSafe Info:")
    print(f"  Owners: {info['owners']}")
    print(f"  Threshold: {info['threshold']}")
    print(f"  Nonce: {info['nonce']}")

    # ==========================================================================
    # STEP 2: Initialize Executor
    # ==========================================================================
    print_section("Step 2: Initialize Executor")

    executor = SafeExecutor(
        private_key=private_key,
        safe_address=safe_address,
        rpc_url=RPC_URL,
    )

    print(f"Executor initialized for Safe: {safe_address}")

    # Check current balances
    safe_usdc = executor.get_usdc_balance()
    eoa_usdc = executor.get_usdc_balance(executor.account.address)
    print(f"Safe USDC Balance: {from_atomic(safe_usdc):.6f} USDC")
    print(f"EOA USDC Balance:  {from_atomic(eoa_usdc):.6f} USDC")

    # ==========================================================================
    # STEP 3: Build & Execute Batch Approvals
    # ==========================================================================
    print_section("Step 3: Batch Approvals")

    # ERC-20 approve ABI
    ERC20_APPROVE_ABI = [{
        "name": "approve",
        "type": "function",
        "inputs": [
            {"name": "spender", "type": "address"},
            {"name": "amount", "type": "uint256"}
        ],
        "outputs": [{"type": "bool"}]
    }]

    # ERC-1155 setApprovalForAll ABI
    ERC1155_APPROVAL_ABI = [{
        "name": "setApprovalForAll",
        "type": "function",
        "inputs": [
            {"name": "operator", "type": "address"},
            {"name": "approved", "type": "bool"}
        ],
        "outputs": []
    }]

    usdc_contract = executor.w3.eth.contract(
        address=Web3.to_checksum_address(USDC_ADDRESS),
        abi=ERC20_APPROVE_ABI
    )

    ctf_contract = executor.w3.eth.contract(
        address=Web3.to_checksum_address(CTF_ADDRESS),
        abi=ERC1155_APPROVAL_ABI
    )

    MAX_UINT256 = 2**256 - 1

    # Build all approval calls
    calls = []

    # USDC Approvals
    usdc_approvals = [
        ("CTF", CTF_ADDRESS),
        ("CTF Exchange", CTF_EXCHANGE_ADDRESS),
        ("NegRisk Exchange", NEGRISK_EXCHANGE_ADDRESS),
        ("NegRisk Adapter", NEGRISK_ADAPTER_ADDRESS),
    ]

    print("USDC (ERC-20) Approvals:")
    for name, spender in usdc_approvals:
        calldata = usdc_contract.encode_abi(
            abi_element_identifier="approve",
            args=[Web3.to_checksum_address(spender), MAX_UINT256]
        )
        calls.append(SafeCall(
            target=USDC_ADDRESS,
            value=0,
            data=bytes.fromhex(calldata[2:]),
            operation=Operation.CALL,
        ))
        print(f"  - USDC -> {name}")

    # CTF Approvals
    ctf_approvals = [
        ("CTF Exchange", CTF_EXCHANGE_ADDRESS),
        ("NegRisk Exchange", NEGRISK_EXCHANGE_ADDRESS),
        ("NegRisk Adapter", NEGRISK_ADAPTER_ADDRESS),
    ]

    print("\nCTF (ERC-1155) Approvals:")
    for name, operator in ctf_approvals:
        calldata = ctf_contract.encode_abi(
            abi_element_identifier="setApprovalForAll",
            args=[Web3.to_checksum_address(operator), True]
        )
        calls.append(SafeCall(
            target=CTF_ADDRESS,
            value=0,
            data=bytes.fromhex(calldata[2:]),
            operation=Operation.CALL,
        ))
        print(f"  - CTF -> {name}")

    print(f"\nTotal calls in batch: {len(calls)}")
    print("\nExecuting multisend transaction...")
    tx_hash = executor.execute_multisend(calls)
    print(f"Approval TX: {tx_hash}")

    # ==========================================================================
    # STEP 4: Deposit USDC into Safe
    # ==========================================================================
    print_section("Step 4: Deposit USDC")

    deposit_amount = to_atomic(DEPOSIT_AMOUNT)
    print(f"Depositing {DEPOSIT_AMOUNT} USDC from EOA to Safe...")

    eoa_usdc = executor.get_usdc_balance(executor.account.address)
    if eoa_usdc < deposit_amount:
        print(f"ERROR: Insufficient EOA balance: {from_atomic(eoa_usdc)} USDC")
        print(f"       Need at least: {DEPOSIT_AMOUNT} USDC")
        print("Exiting - please fund your EOA with USDC first.")
        sys.exit(1)

    tx_hash = executor.deposit_funds(USDC_ADDRESS, deposit_amount)
    print(f"Deposit TX: {tx_hash}")

    # Check new balance
    safe_usdc = executor.get_usdc_balance()
    print(f"New Safe USDC Balance: {from_atomic(safe_usdc)} USDC")

    # ==========================================================================
    # STEP 5: Split Position
    # ==========================================================================
    print_section("Step 5: Split Position")

    if not CONDITION_ID:
        print("WARNING: CONDITION_ID not set in .env")
        print("Skipping split, merge, and position operations...")
    else:
        split_amount = to_atomic(SPLIT_AMOUNT)
        print(f"Splitting {SPLIT_AMOUNT} USDC into YES/NO tokens...")
        print(f"  Condition ID: {CONDITION_ID}")

        safe_usdc = executor.get_usdc_balance()
        if safe_usdc < split_amount:
            print(f"ERROR: Insufficient Safe balance: {from_atomic(safe_usdc):.6f} USDC")
        else:
            tx_hash = executor.split_position(
                collateral_token=USDC_ADDRESS,
                condition_id=CONDITION_ID,
                amount=split_amount,
            )
            print(f"Split TX: {tx_hash}")

            # Check position balances
            try:
                balances = executor.get_position_balances(
                    collateral_token=USDC_ADDRESS,
                    condition_id=CONDITION_ID,
                )
                print(f"\nPosition Balances:")
                print(f"  YES: {balances.yes_balance} (token ID: {balances.yes_token_id})")
                print(f"  NO:  {balances.no_balance} (token ID: {balances.no_token_id})")
            except Exception as e:
                print(f"Could not fetch position balances: {e}")

            # ==================================================================
            # STEP 6: Merge Position
            # ==================================================================
            print_section("Step 6: Merge Position")

            merge_amount = to_atomic(MERGE_AMOUNT)
            print(f"Merging {MERGE_AMOUNT} USDC worth of YES/NO tokens...")

            try:
                balances = executor.get_position_balances(
                    collateral_token=USDC_ADDRESS,
                    condition_id=CONDITION_ID,
                )
                min_balance = min(balances.yes_balance, balances.no_balance)

                if min_balance < merge_amount:
                    print(f"Adjusting merge amount to available: {from_atomic(min_balance):.6f}")
                    merge_amount = min_balance

                if merge_amount > 0:
                    tx_hash = executor.merge_positions(
                        collateral_token=USDC_ADDRESS,
                        condition_id=CONDITION_ID,
                        amount=merge_amount,
                    )
                    print(f"Merge TX: {tx_hash}")

                    # Check new balances
                    balances = executor.get_position_balances(
                        collateral_token=USDC_ADDRESS,
                        condition_id=CONDITION_ID,
                    )
                    print(f"\nNew Position Balances:")
                    print(f"  YES: {balances.yes_balance}")
                    print(f"  NO:  {balances.no_balance}")

                    safe_usdc = executor.get_usdc_balance()
                    print(f"Safe USDC Balance: {from_atomic(safe_usdc):.6f} USDC")
                else:
                    print("No tokens to merge")
            except Exception as e:
                print(f"Merge failed: {e}")

    # ==========================================================================
    # STEP 7: Withdraw USDC
    # ==========================================================================
    print_section("Step 7: Withdraw USDC")

    withdraw_amount = to_atomic(WITHDRAW_AMOUNT)
    print(f"Withdrawing {WITHDRAW_AMOUNT} USDC from Safe to EOA...")

    safe_usdc = executor.get_usdc_balance()
    if safe_usdc < withdraw_amount:
        print(f"Adjusting withdraw amount to available: {from_atomic(safe_usdc):.6f}")
        withdraw_amount = safe_usdc

    if withdraw_amount > 0:
        tx_hash = executor.withdraw_funds(
            token_address=USDC_ADDRESS,
            to_address=executor.account.address,
            amount=withdraw_amount,
        )
        print(f"Withdraw TX: {tx_hash}")

        # Check final balances
        safe_usdc = executor.get_usdc_balance()
        eoa_usdc = executor.get_usdc_balance(executor.account.address)
        print(f"\nFinal Balances:")
        print(f"  Safe USDC: {from_atomic(safe_usdc):.6f}")
        print(f"  EOA USDC:  {from_atomic(eoa_usdc):.6f}")
    else:
        print("No USDC to withdraw")

    # ==========================================================================
    # SUMMARY
    # ==========================================================================
    print_section("Complete!")
    print("Full flow executed successfully:")
    print("  1. Safe wallet created/verified")
    print("  2. All approvals set (7 calls in 1 tx)")
    print("  3. USDC deposited to Safe")
    if CONDITION_ID:
        print("  4. USDC split into YES/NO tokens")
        print("  5. YES/NO tokens merged back to USDC")
    print("  6. USDC withdrawn from Safe")


if __name__ == "__main__":
    main()

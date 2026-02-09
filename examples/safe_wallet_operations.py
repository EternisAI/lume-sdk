#!/usr/bin/env python3
"""
Safe Wallet Operations - Gasless Relay Flow
============================================

This example executes the full onboarding + trading flow for wallet-auth users:
1. Register wallet user (deploy Safe + batch approvals via relay - gasless)
2. Check onboarding status
3. Deposit USDC into Safe from EOA (only step requiring gas)
4. Pay 1 USDC relay fee (gasless)
5. Split USDC into YES/NO tokens (gasless via relay)
6. Merge YES/NO tokens back to USDC (gasless via relay)

Steps 1, 4-6 are gasless -- executed via the relay server.
Only step 3 (deposit from EOA) requires gas.

SETUP
-----
1. Create .env file with:
   PRIVATE_KEY=0x...
   CONDITION_ID=0x...  (get from Lume market)

2. Run: python examples/safe_wallet_operations.py
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

# =============================================================================
# CONFIGURATION
# =============================================================================

PRIVATE_KEY = os.getenv("PRIVATE_KEY", "")
RPC_URL = os.getenv("RPC_URL", "")

# Condition ID for split/merge - get this from a Lume market
CONDITION_ID = os.getenv("CONDITION_ID", "")

# Amounts (in USDC with 6 decimals)
DEPOSIT_AMOUNT = 2.0  # 2 USDC (1 for relay fee + 1 for trading)
SPLIT_AMOUNT = 0.5    # 0.5 USDC to split
MERGE_AMOUNT = 0.25   # 0.25 USDC worth to merge

# =============================================================================
# IMPORTS
# =============================================================================

from web3 import Web3
from eth_account import Account
from safe_eth.eth import EthereumClient
from safe_eth.eth.constants import NULL_ADDRESS
from safe_eth.safe import Safe
from safe_eth.safe.safe_tx import SafeTx

from lume import (
    AgentClient,
    SafeCall,
    SafeWalletManager,
    Operation,
    CTF_ADDRESS,
    USDC_ADDRESS,
    CTF_EXCHANGE_ADDRESS,
    FEE_RECIPIENT_ADDRESS,
    NEGRISK_ADAPTER_ADDRESS,
    NEGRISK_EXCHANGE_ADDRESS,
    SAFE_MULTISEND,
    SAFE_PROXY_FACTORY,
    to_atomic,
    from_atomic,
)
from lume.constants import ZERO_ADDRESS, get_config_with_env_overrides
from lume.safe.wallet_manager import SAFE_PROXY_FACTORY_ABI

SAFE_TX_VERSION = "1.5.0"


def print_section(title: str):
    print(f"\n{'=' * 60}")
    print(f" {title}")
    print(f"{'=' * 60}\n")


# =============================================================================
# CALLDATA BUILDERS
# =============================================================================

# Minimal ABIs for encoding calldata
ERC20_APPROVE_ABI = [{
    "name": "approve",
    "type": "function",
    "inputs": [
        {"name": "spender", "type": "address"},
        {"name": "amount", "type": "uint256"}
    ],
    "outputs": [{"type": "bool"}]
}]

ERC20_TRANSFER_ABI = [{
    "name": "transfer",
    "type": "function",
    "inputs": [
        {"name": "to", "type": "address"},
        {"name": "amount", "type": "uint256"}
    ],
    "outputs": [{"type": "bool"}]
}]

ERC1155_APPROVAL_ABI = [{
    "name": "setApprovalForAll",
    "type": "function",
    "inputs": [
        {"name": "operator", "type": "address"},
        {"name": "approved", "type": "bool"}
    ],
    "outputs": []
}]

MULTISEND_ABI = [{
    "name": "multiSend",
    "type": "function",
    "inputs": [
        {"name": "transactions", "type": "bytes"}
    ],
    "outputs": []
}]

MAX_UINT256 = 2**256 - 1


def build_safe_deploy_calldata(wallet_mgr: SafeWalletManager) -> tuple[str, str]:
    """Build the calldata for Safe wallet deployment via relay.

    Returns:
        (target, data) tuple where target is the factory address
        and data is the ABI-encoded createProxy calldata.
    """
    w3 = wallet_mgr.w3
    factory = w3.eth.contract(
        address=Web3.to_checksum_address(SAFE_PROXY_FACTORY),
        abi=SAFE_PROXY_FACTORY_ABI,
    )

    # Build EIP-712 signature for createProxy
    v, r, s = wallet_mgr._build_eip712_signature(
        payment_token=ZERO_ADDRESS,
        payment=0,
        payment_receiver=ZERO_ADDRESS,
    )

    # Encode the createProxy function call
    calldata = factory.encode_abi(
        abi_element_identifier="createProxy",
        args=[
            Web3.to_checksum_address(ZERO_ADDRESS),  # paymentToken
            0,                                         # payment
            Web3.to_checksum_address(ZERO_ADDRESS),  # paymentReceiver
            (v, r, s),                                 # signature
        ],
    )

    return SAFE_PROXY_FACTORY, calldata


def build_approvals_calldata(
    w3: Web3,
    safe_address: str,
    owner_private_key: str,
    rpc_url: str,
    safe_nonce: int | None = None,
) -> tuple[str, str]:
    """Build Safe execTransaction calldata for approvals via multiSend.

    Returns:
        (target, data) tuple where target is the Safe address
        and data is the ABI-encoded execTransaction calldata.
    """
    eth_client = EthereumClient(rpc_url)
    owner_address = Web3.to_checksum_address(Account.from_key(owner_private_key).address)
    usdc_contract = w3.eth.contract(
        address=Web3.to_checksum_address(USDC_ADDRESS),
        abi=ERC20_APPROVE_ABI,
    )
    ctf_contract = w3.eth.contract(
        address=Web3.to_checksum_address(CTF_ADDRESS),
        abi=ERC1155_APPROVAL_ABI,
    )

    calls: list[SafeCall] = []

    # 4 USDC (ERC-20) approvals
    usdc_spenders = [
        ("CTF", CTF_ADDRESS),
        ("CTF Exchange", CTF_EXCHANGE_ADDRESS),
        ("NegRisk Exchange", NEGRISK_EXCHANGE_ADDRESS),
        ("NegRisk Adapter", NEGRISK_ADAPTER_ADDRESS),
    ]
    print("  USDC (ERC-20) Approvals:")
    for name, spender in usdc_spenders:
        cd = usdc_contract.encode_abi(
            abi_element_identifier="approve",
            args=[Web3.to_checksum_address(spender), MAX_UINT256],
        )
        calls.append(SafeCall(
            target=USDC_ADDRESS, value=0,
            data=bytes.fromhex(cd[2:]), operation=Operation.CALL,
        ))
        print(f"    - USDC -> {name}")

    # 3 CTF (ERC-1155) approvals
    ctf_operators = [
        ("CTF Exchange", CTF_EXCHANGE_ADDRESS),
        ("NegRisk Exchange", NEGRISK_EXCHANGE_ADDRESS),
        ("NegRisk Adapter", NEGRISK_ADAPTER_ADDRESS),
    ]
    print("  CTF (ERC-1155) Approvals:")
    for name, operator in ctf_operators:
        cd = ctf_contract.encode_abi(
            abi_element_identifier="setApprovalForAll",
            args=[Web3.to_checksum_address(operator), True],
        )
        calls.append(SafeCall(
            target=CTF_ADDRESS, value=0,
            data=bytes.fromhex(cd[2:]), operation=Operation.CALL,
        ))
        print(f"    - CTF -> {name}")

    print(f"  Total calls in batch: {len(calls)}")

    # Pack into multiSend calldata
    packed = b""
    for call in calls:
        target_bytes = bytes.fromhex(call.target[2:])
        value_bytes = call.value.to_bytes(32, "big")
        data_len = len(call.data).to_bytes(32, "big")
        packed += bytes([call.operation]) + target_bytes + value_bytes + data_len + call.data

    multisend_contract = w3.eth.contract(
        address=Web3.to_checksum_address(SAFE_MULTISEND),
        abi=MULTISEND_ABI,
    )
    multisend_data = multisend_contract.encode_abi(
        abi_element_identifier="multiSend",
        args=[packed],
    )

    # Build Safe execTransaction calldata (delegatecall to MultiSend)
    safe_address = Web3.to_checksum_address(safe_address)
    if safe_nonce is None:
        if w3.eth.get_code(safe_address) != b"":
            safe = Safe(safe_address, eth_client)
            safe_nonce = safe.retrieve_nonce()
        else:
            safe_nonce = 0

    safe_tx = SafeTx(
        eth_client,
        safe_address,
        Web3.to_checksum_address(SAFE_MULTISEND),
        0,
        bytes.fromhex(multisend_data[2:]),
        int(Operation.DELEGATECALL),
        safe_tx_gas=0,
        base_gas=0,
        gas_price=0,
        gas_token=NULL_ADDRESS,
        refund_receiver=NULL_ADDRESS,
        signatures=b"",
        safe_nonce=safe_nonce,
        safe_version=SAFE_TX_VERSION,
        chain_id=w3.eth.chain_id,
    )
    safe_tx.sign(owner_private_key)
    exec_tx_data = safe_tx.w3_tx.build_transaction(
        {"from": owner_address, "gas": 1}
    )["data"]

    return safe_address, exec_tx_data


def build_relay_fee_calldata(
    w3: Web3,
    safe_address: str,
    owner_private_key: str,
    rpc_url: str,
    safe_nonce: int | None = None,
) -> tuple[str, str]:
    """Build Safe execTransaction calldata for the 1 USDC relay fee.

    Returns:
        (target, data) tuple where target is the Safe address
        and data is the ABI-encoded execTransaction calldata.
    """
    eth_client = EthereumClient(rpc_url)
    owner_address = Web3.to_checksum_address(Account.from_key(owner_private_key).address)

    usdc_contract = w3.eth.contract(
        address=Web3.to_checksum_address(USDC_ADDRESS),
        abi=ERC20_TRANSFER_ABI,
    )

    relay_fee = to_atomic(1.0)  # 1 USDC
    transfer_data = usdc_contract.encode_abi(
        abi_element_identifier="transfer",
        args=[Web3.to_checksum_address(FEE_RECIPIENT_ADDRESS), relay_fee],
    )

    # Wrap in Safe execTransaction (CALL to USDC contract)
    safe_address = Web3.to_checksum_address(safe_address)
    if safe_nonce is None:
        if w3.eth.get_code(safe_address) != b"":
            safe = Safe(safe_address, eth_client)
            safe_nonce = safe.retrieve_nonce()
        else:
            safe_nonce = 0

    safe_tx = SafeTx(
        eth_client,
        safe_address,
        Web3.to_checksum_address(USDC_ADDRESS),
        0,
        bytes.fromhex(transfer_data[2:]),
        0,  # CALL (not delegatecall)
        safe_tx_gas=0,
        base_gas=0,
        gas_price=0,
        gas_token=NULL_ADDRESS,
        refund_receiver=NULL_ADDRESS,
        signatures=b"",
        safe_nonce=safe_nonce,
        safe_version=SAFE_TX_VERSION,
        chain_id=w3.eth.chain_id,
    )
    safe_tx.sign(owner_private_key)
    exec_tx_data = safe_tx.w3_tx.build_transaction(
        {"from": owner_address, "gas": 1}
    )["data"]

    return safe_address, exec_tx_data


# =============================================================================
# MAIN
# =============================================================================

def main():
    # ==========================================================================
    # CHECK CONFIGURATION
    # ==========================================================================
    if not PRIVATE_KEY:
        print("ERROR: Set PRIVATE_KEY in .env file")
        sys.exit(1)

    private_key = PRIVATE_KEY if PRIVATE_KEY.startswith("0x") else f"0x{PRIVATE_KEY}"

    config = get_config_with_env_overrides()
    global RPC_URL
    if not RPC_URL:
        RPC_URL = config.rpc_url
    print_section("Configuration")
    print(f"Chain ID:              {config.chain_id}")
    print(f"RPC URL:               {RPC_URL}")
    print(f"CTF:                   {CTF_ADDRESS}")
    print(f"USDC:                  {USDC_ADDRESS}")
    print(f"CTF Exchange:          {CTF_EXCHANGE_ADDRESS}")
    print(f"NegRisk Exchange:      {NEGRISK_EXCHANGE_ADDRESS}")
    print(f"NegRisk Adapter:       {NEGRISK_ADAPTER_ADDRESS}")
    print(f"Fee Recipient:         {FEE_RECIPIENT_ADDRESS}")
    print(f"Condition ID:          {CONDITION_ID[:20] + '...' if CONDITION_ID else 'NOT SET'}")

    # ==========================================================================
    # Initialize SDK client (wallet-auth)
    # ==========================================================================
    print_section("Initialize Client")

    client = AgentClient(private_key=private_key)
    info = client.register()
    print(f"EOA Address:   {client.eoa_address}")
    print(f"User ID:       {info.user_id}")
    print(f"Proxy Wallet:  {info.proxy_wallet_address}")

    # Check current onboarding status
    status = client.get_onboarding_status()
    if status is None:
        print("Not a wallet user -- onboarding not required.")
        return

    print(f"\nOnboarding Status:")
    print(f"  Safe Deployed:        {status.safe_deployed}")
    print(f"  Approvals Completed:  {status.approvals_completed}")
    print(f"  Relay Fee Paid:       {status.relay_fee_paid}")
    print(f"  Fully Onboarded:      {status.is_fully_onboarded}")
    if status.next_step:
        print(f"  Next Step:            {status.next_step.value}")

    # ==========================================================================
    # STEP 1: Register Wallet User (Safe deploy + approvals via relay)
    # ==========================================================================
    if not status.safe_deployed or not status.approvals_completed:
        print_section("Step 1: Register Wallet User (gasless)")
        print("Deploying Safe wallet + setting up 7 contract approvals via relay...")

        # Need a web3 instance to build calldata
        w3 = Web3(Web3.HTTPProvider(RPC_URL))
        wallet_mgr = SafeWalletManager(private_key=private_key, rpc_url=RPC_URL)

        # Build Safe deployment calldata
        safe_target, safe_data = build_safe_deploy_calldata(wallet_mgr)
        print(f"  Safe deploy target: {safe_target}")

        # Build approval calldata (Safe execTransaction -> multiSend)
        safe_address = wallet_mgr.compute_safe_address()
        approvals_target, approvals_data = build_approvals_calldata(
            w3, safe_address, private_key, RPC_URL
        )
        print(f"  Approvals target:   {approvals_target}")

        # Send via relay (gasless!)
        print("\n  Sending to relay server...")
        result = client.register_wallet_user(
            safe_deploy_target=safe_target,
            safe_deploy_data=safe_data,
            approvals_target=approvals_target,
            approvals_data=approvals_data,
        )
        print(f"  Success: {result.success}")
        if result.tx_hash:
            print(f"  TX Hash: {result.tx_hash}")
        if result.error:
            print(f"  Error:   {result.error}")
            sys.exit(1)
    else:
        print_section("Step 1: Already registered (skipping)")

    # ==========================================================================
    # STEP 2: Deposit USDC into Safe from EOA (requires gas)
    # ==========================================================================
    print_section("Step 2: Deposit USDC from EOA to Safe")

    w3 = Web3(Web3.HTTPProvider(RPC_URL))
    safe_address = client.proxy_wallet
    print(f"Safe Address: {safe_address}")

    usdc = w3.eth.contract(
        address=Web3.to_checksum_address(USDC_ADDRESS),
        abi=ERC20_TRANSFER_ABI + [{
            "name": "balanceOf",
            "type": "function",
            "inputs": [{"name": "account", "type": "address"}],
            "outputs": [{"name": "", "type": "uint256"}],
        }],
    )

    eoa_balance = usdc.functions.balanceOf(client.eoa_address).call()
    safe_balance = usdc.functions.balanceOf(Web3.to_checksum_address(safe_address)).call()
    print(f"EOA USDC:  {from_atomic(eoa_balance):.6f}")
    print(f"Safe USDC: {from_atomic(safe_balance):.6f}")

    deposit_amount = to_atomic(DEPOSIT_AMOUNT)
    if safe_balance < deposit_amount:
        needed = deposit_amount - safe_balance
        if eoa_balance < needed:
            print(f"ERROR: Insufficient EOA balance. Need {from_atomic(needed):.6f} more USDC.")
            sys.exit(1)

        print(f"Depositing {from_atomic(needed):.6f} USDC from EOA to Safe...")
        account = Account.from_key(private_key)

        # Approve Safe to pull USDC if needed
        allowance = usdc.functions.allowance(
            account.address, Web3.to_checksum_address(safe_address)
        ).call() if hasattr(usdc.functions, 'allowance') else 0

        # Direct transfer from EOA to Safe
        tx = usdc.functions.transfer(
            Web3.to_checksum_address(safe_address), needed
        ).build_transaction({
            "from": account.address,
            "nonce": w3.eth.get_transaction_count(account.address),
            "gas": 100000,
            "gasPrice": w3.eth.gas_price,
        })
        signed = account.sign_transaction(tx)
        tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
        receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
        print(f"Deposit TX: {tx_hash.hex()} (status: {receipt['status']})")

        safe_balance = usdc.functions.balanceOf(Web3.to_checksum_address(safe_address)).call()
        print(f"New Safe USDC: {from_atomic(safe_balance):.6f}")
    else:
        print("Safe already has sufficient USDC.")

    # ==========================================================================
    # STEP 3: Pay Relay Fee (gasless)
    # ==========================================================================
    status = client.get_onboarding_status()
    if status and not status.relay_fee_paid:
        print_section("Step 3: Pay Relay Fee (gasless)")
        print(f"Paying 1 USDC relay fee to {FEE_RECIPIENT_ADDRESS}...")

        fee_target, fee_data = build_relay_fee_calldata(
            w3, client.proxy_wallet, private_key, RPC_URL
        )
        result = client.pay_relay_fee(target=fee_target, data=fee_data)
        print(f"  Success: {result.success}")
        if result.tx_hash:
            print(f"  TX Hash: {result.tx_hash}")
        if result.error:
            print(f"  Error:   {result.error}")
            sys.exit(1)
    else:
        print_section("Step 3: Relay fee already paid (skipping)")

    # ==========================================================================
    # STEP 4: Verify fully onboarded
    # ==========================================================================
    print_section("Step 4: Verify Onboarding")
    status = client.get_onboarding_status()
    if status:
        print(f"  Safe Deployed:        {status.safe_deployed}")
        print(f"  Approvals Completed:  {status.approvals_completed}")
        print(f"  Relay Fee Paid:       {status.relay_fee_paid}")
        print(f"  Fully Onboarded:      {status.is_fully_onboarded}")

    if not status or not status.is_fully_onboarded:
        print("\nERROR: Onboarding not complete. Cannot proceed with relay transactions.")
        sys.exit(1)

    print("\nOnboarding complete! All relay transactions are now enabled.")

    # ==========================================================================
    # STEP 5: Split Position (gasless via relay)
    # ==========================================================================
    if not CONDITION_ID:
        print_section("Step 5: Split Position")
        print("WARNING: CONDITION_ID not set in .env")
        print("Skipping split and merge operations...")
    else:
        # Build split calldata
        from lume.safe.executor import CTF_ABI

        ctf = w3.eth.contract(
            address=Web3.to_checksum_address(CTF_ADDRESS), abi=CTF_ABI
        )
        condition_id_bytes = bytes.fromhex(CONDITION_ID[2:].zfill(64)) if CONDITION_ID.startswith("0x") else bytes.fromhex(CONDITION_ID.zfill(64))

        print_section("Step 5: Split Position (gasless)")
        split_amount = to_atomic(SPLIT_AMOUNT)
        print(f"Splitting {SPLIT_AMOUNT} USDC into YES/NO tokens...")

        split_calldata = ctf.encode_abi(
            abi_element_identifier="splitPosition",
            args=[
                Web3.to_checksum_address(USDC_ADDRESS),
                bytes(32),  # parentCollectionId = 0
                condition_id_bytes,
                [1, 2],     # binary partition
                split_amount,
            ],
        )
        result = client.relay_safe_transaction(target=CTF_ADDRESS, data=split_calldata)
        print(f"  Success: {result.success}")
        if result.tx_hash:
            print(f"  TX Hash: {result.tx_hash}")
        if result.error:
            print(f"  Error:   {result.error}")

        # ==================================================================
        # STEP 6: Merge Position (gasless via relay)
        # ==================================================================
        print_section("Step 6: Merge Position (gasless)")
        merge_amount = to_atomic(MERGE_AMOUNT)
        print(f"Merging {MERGE_AMOUNT} USDC worth of YES/NO tokens...")

        merge_calldata = ctf.encode_abi(
            abi_element_identifier="mergePositions",
            args=[
                Web3.to_checksum_address(USDC_ADDRESS),
                bytes(32),
                condition_id_bytes,
                [1, 2],
                merge_amount,
            ],
        )
        result = client.relay_safe_transaction(target=CTF_ADDRESS, data=merge_calldata)
        print(f"  Success: {result.success}")
        if result.tx_hash:
            print(f"  TX Hash: {result.tx_hash}")
        if result.error:
            print(f"  Error:   {result.error}")

    # ==========================================================================
    # SUMMARY
    # ==========================================================================
    print_section("Complete!")
    print("Full gasless relay flow executed successfully:")
    print("  1. Safe wallet deployed + 7 approvals set (gasless via relay)")
    print("  2. USDC deposited from EOA to Safe")
    print("  3. 1 USDC relay fee paid (gasless via relay)")
    if CONDITION_ID:
        print("  4. USDC split into YES/NO tokens (gasless via relay)")
        print("  5. YES/NO tokens merged back to USDC (gasless via relay)")


if __name__ == "__main__":
    main()

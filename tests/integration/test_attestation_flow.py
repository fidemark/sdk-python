"""End-to-end attest -> verify -> revoke against the local devnet.

Skipped unless `FIDEMARK_RUN_INTEGRATION=1` and `npm run dev:chain` is live in
sources/contracts. Mirrors the TS integration suite's wallet strategy: each
test funds a freshly generated wallet from Hardhat account 0 so chain state
never leaks across runs.
"""
from __future__ import annotations

import os
import time

import pytest
from eth_account import Account
from web3 import Web3

from fidemark import (
    AttestAIInput,
    AttestHumanInput,
    Fidemark,
    load_local_network,
)

pytestmark = pytest.mark.skipif(
    os.environ.get("FIDEMARK_RUN_INTEGRATION") != "1",
    reason="set FIDEMARK_RUN_INTEGRATION=1 with the local devnet running",
)

HARDHAT_PRIV0 = "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80"
FUND_AMOUNT_WEI = 5 * 10**17  # 0.5 ETH each


def _fund_wallet(w3: Web3, recipient: str) -> None:
    funder = Account.from_key(HARDHAT_PRIV0)
    tx = {
        "from": funder.address,
        "to": Web3.to_checksum_address(recipient),
        "value": FUND_AMOUNT_WEI,
        "nonce": w3.eth.get_transaction_count(funder.address, "pending"),
        "gas": 21000,
        "gasPrice": w3.eth.gas_price,
        "chainId": w3.eth.chain_id,
    }
    signed = funder.sign_transaction(tx)
    h = w3.eth.send_raw_transaction(signed.raw_transaction)
    w3.eth.wait_for_transaction_receipt(h)


@pytest.fixture(scope="module")
def network():
    return load_local_network()


@pytest.fixture()
def fid(network):
    w3 = Web3(Web3.HTTPProvider(network.rpc_url))
    acct = Account.create()
    _fund_wallet(w3, acct.address)
    return Fidemark(network=network, private_key=acct.key.hex(), verify_url_base="http://localhost:3100")


def test_attest_human_then_verify(fid: Fidemark) -> None:
    res = fid.attest_human(
        AttestHumanInput(
            content=f"python sdk integration test {time.time()}",
            content_type="text/plain",
        )
    )
    assert res.uid.startswith("0x")
    assert res.tx_hash.startswith("0x")

    a = fid.verify(res.uid)
    assert a.type == "human"
    assert a.human is not None
    assert a.human.proof_method == "wallet-signed"


def test_attest_ai_then_verify_by_hash(fid: Fidemark) -> None:
    payload = f"ai output {time.time()}"
    res = fid.attest_ai(
        AttestAIInput(
            content=payload,
            model_id="claude-opus-4-7",
            provider="anthropic",
            prompt="Say hi",
        )
    )
    assert res.uid.startswith("0x")

    matches = fid.verify_by_hash(_hash(payload))
    assert any(m.uid == res.uid for m in matches)


def test_revoke_round_trip(fid: Fidemark) -> None:
    res = fid.attest_human(
        AttestHumanInput(
            content=f"revocable {time.time()}",
            content_type="text/plain",
        )
    )
    fid.revoke(res.uid)
    a = fid.verify(res.uid)
    assert a.revoked is True


def _hash(s: str) -> str:
    from fidemark import hash_content

    return hash_content(s)

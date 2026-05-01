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
    AttestHumanWithPoPInput,
    Fidemark,
    FidemarkError,
    WorldIdProof,
    external_nullifier_for,
    load_local_network,
    signal_hash_for,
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


# ---------------------------------------------------------------------------
# PoP / Verified-human flow against MockWorldID
# ---------------------------------------------------------------------------

MOCK_WORLD_ID_ABI = [
    {
        "type": "function",
        "name": "registerProof",
        "stateMutability": "nonpayable",
        "inputs": [
            {"name": "root", "type": "uint256"},
            {"name": "groupId", "type": "uint256"},
            {"name": "signalHash", "type": "uint256"},
            {"name": "nullifierHash", "type": "uint256"},
            {"name": "externalNullifier", "type": "uint256"},
            {"name": "proof", "type": "uint256[8]"},
            {"name": "willSucceed", "type": "bool"},
        ],
        "outputs": [],
    },
]


def _register_mock_proof(
    network,
    funder_account,
    *,
    root: int,
    group_id: int,
    signal_hash: int,
    nullifier_hash: int,
    external_nullifier: int,
    proof: tuple[int, ...],
    will_succeed: bool,
) -> None:
    """Register a deterministic decision on MockWorldID for a (root, signal,
    nullifier, ext_nul, proof) tuple. Funder pays gas; cheap and avoids needing
    a per-test mock-owner wallet."""
    w3 = Web3(Web3.HTTPProvider(network.rpc_url))
    mock = w3.eth.contract(
        address=Web3.to_checksum_address(network.contracts.world_id_verifier),
        abi=MOCK_WORLD_ID_ABI,
    )
    fn = mock.functions.registerProof(
        root, group_id, signal_hash, nullifier_hash, external_nullifier, list(proof), will_succeed
    )
    tx = fn.build_transaction(
        {
            "from": funder_account.address,
            "nonce": w3.eth.get_transaction_count(funder_account.address, "pending"),
            "value": 0,
            "chainId": network.chain_id,
        }
    )
    signed = funder_account.sign_transaction(tx)
    h = w3.eth.send_raw_transaction(signed.raw_transaction)
    w3.eth.wait_for_transaction_receipt(h)


def _pop_inputs(network, attester: str, content: str):
    content_hash = _hash(content)
    root = int(time.time_ns()) & ((1 << 60) - 1)
    nullifier_hash = (int(time.time_ns()) ^ 0xABCDEF) & ((1 << 60) - 1)
    proof = tuple(11 + i for i in range(8))
    ext_nul = external_nullifier_for(network.world_id.app_id, content_hash)
    signal_hash = signal_hash_for(content_hash, attester)
    return content_hash, root, nullifier_hash, proof, ext_nul, signal_hash


def test_attest_human_with_pop_round_trip(fid: Fidemark, network) -> None:
    if not network.world_id or not network.contracts.world_id_verifier:
        pytest.skip("local network has no World ID config")
    funder = Account.from_key(HARDHAT_PRIV0)
    content = f"pop happy path {time.time_ns()}"
    _, root, nullifier_hash, proof, ext_nul, signal_hash = _pop_inputs(network, fid.address, content)
    _register_mock_proof(
        network,
        funder,
        root=root,
        group_id=network.world_id.group_id,
        signal_hash=signal_hash,
        nullifier_hash=nullifier_hash,
        external_nullifier=ext_nul,
        proof=proof,
        will_succeed=True,
    )

    res = fid.attest_human_with_pop(
        AttestHumanWithPoPInput(
            content=content,
            content_type="text/article",
            world_id_proof=WorldIdProof(
                root=root,
                nullifier_hash=nullifier_hash,
                proof=proof,
            ),
        )
    )
    assert res.uid.startswith("0x")
    a = fid.verify(res.uid)
    assert a.type == "pop"
    assert a.pop is not None
    assert a.pop.proof_method == "pop-verified-worldid"


def test_attest_human_with_pop_replay_rejected(fid: Fidemark, network) -> None:
    if not network.world_id or not network.contracts.world_id_verifier:
        pytest.skip("local network has no World ID config")
    funder = Account.from_key(HARDHAT_PRIV0)
    content = f"pop replay {time.time_ns()}"
    _, root, nullifier_hash, proof, ext_nul, signal_hash = _pop_inputs(network, fid.address, content)
    _register_mock_proof(
        network,
        funder,
        root=root,
        group_id=network.world_id.group_id,
        signal_hash=signal_hash,
        nullifier_hash=nullifier_hash,
        external_nullifier=ext_nul,
        proof=proof,
        will_succeed=True,
    )
    fid.attest_human_with_pop(
        AttestHumanWithPoPInput(
            content=content,
            content_type="text/article",
            world_id_proof=WorldIdProof(root=root, nullifier_hash=nullifier_hash, proof=proof),
        )
    )
    with pytest.raises(FidemarkError) as exc_info:
        fid.attest_human_with_pop(
            AttestHumanWithPoPInput(
                content=content,
                content_type="text/article",
                world_id_proof=WorldIdProof(root=root, nullifier_hash=nullifier_hash, proof=proof),
            )
        )
    assert exc_info.value.code == "VALIDATION_REJECTED"


def test_attest_human_with_pop_rejects_invalid_proof(fid: Fidemark, network) -> None:
    if not network.world_id or not network.contracts.world_id_verifier:
        pytest.skip("local network has no World ID config")
    funder = Account.from_key(HARDHAT_PRIV0)
    content = f"pop forged {time.time_ns()}"
    _, root, nullifier_hash, proof, ext_nul, signal_hash = _pop_inputs(network, fid.address, content)
    _register_mock_proof(
        network,
        funder,
        root=root,
        group_id=network.world_id.group_id,
        signal_hash=signal_hash,
        nullifier_hash=nullifier_hash,
        external_nullifier=ext_nul,
        proof=proof,
        will_succeed=False,
    )
    with pytest.raises(FidemarkError) as exc_info:
        fid.attest_human_with_pop(
            AttestHumanWithPoPInput(
                content=content,
                content_type="text/article",
                world_id_proof=WorldIdProof(root=root, nullifier_hash=nullifier_hash, proof=proof),
            )
        )
    assert exc_info.value.code == "VALIDATION_REJECTED"


# ---------------------------------------------------------------------------
# Off-chain delegated -> publish_offchain bridge
# ---------------------------------------------------------------------------


def test_publish_offchain_promotes_envelope(fid: Fidemark, network) -> None:
    """Alice signs a delegated envelope; Bob (a separate client) publishes it.
    On-chain attester is Alice; tx is paid by Bob."""
    w3 = Web3(Web3.HTTPProvider(network.rpc_url))
    bob = Account.create()
    _fund_wallet(w3, bob.address)
    bob_client = Fidemark(network=network, private_key=bob.key.hex())

    envelope = fid.attest_human_offchain(
        AttestHumanInput(
            content=f"delegated bridge {time.time_ns()}",
            content_type="text/article",
        ),
        sign_with_delegated=True,
    )
    assert envelope.delegated is not None
    assert envelope.attester.lower() == fid.address.lower()

    res = bob_client.publish_offchain(envelope)
    assert res.uid.startswith("0x")
    # The on-chain UID is recomputed at publish time, so it must differ from
    # the off-chain envelope UID even though the payload is identical.
    assert res.uid != envelope.uid

    on_chain = bob_client.verify(res.uid)
    assert on_chain.type == "human"
    # On-chain attester is the original off-chain signer (Alice), not Bob.
    assert on_chain.attester.lower() == fid.address.lower()


def _hash(s: str) -> str:
    from fidemark import hash_content

    return hash_content(s)

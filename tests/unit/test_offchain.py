"""Off-chain envelope round trip: sign, decode, verify, tamper-detect."""
from __future__ import annotations

from eth_account import Account

from fidemark import (
    NetworkConfig,
    decode_offchain,
    sign_human_offchain,
    verify_offchain,
)
from fidemark.networks import NetworkContracts, NetworkSchemas
from fidemark.offchain import envelope_from_json, envelope_to_json

ACCT = Account.create()
PRIV = ACCT.key.hex()


def _network() -> NetworkConfig:
    return NetworkConfig(
        name="local",
        chain_id=31337,
        rpc_url="http://localhost:8545",
        contracts=NetworkContracts(
            eas="0x" + "ee" * 20,
            schema_registry="0x" + "5c" * 20,
            resolver="0x" + "33" * 20,
        ),
        schemas=NetworkSchemas(
            human="0x" + "ab" * 32,
            ai="0x" + "cd" * 32,
        ),
    )


def test_sign_and_verify_human_offchain():
    network = _network()
    envelope = sign_human_offchain(
        PRIV,
        network,
        content="hello world",
        content_type="text/plain",
        created_at=1700000000,
        proof_method="wallet-signed",
    )
    assert envelope.attester.lower() == ACCT.address.lower()
    assert envelope.signed.message.schema == network.schemas.human
    assert envelope.signed.uid.startswith("0x")
    assert verify_offchain(envelope, network) is True


def test_decode_offchain_returns_signed_fields():
    network = _network()
    envelope = sign_human_offchain(
        PRIV,
        network,
        content="payload",
        content_type="text/plain",
        created_at=1700000000,
    )
    decoded = decode_offchain(envelope)
    assert decoded["contentType"] == "text/plain"
    assert decoded["creator"].lower() == ACCT.address.lower()
    assert decoded["proofMethod"] == "wallet-signed"


def test_verify_rejects_envelope_signed_for_other_network():
    network = _network()
    other = _network()
    other.chain_id = 99999
    envelope = sign_human_offchain(PRIV, network, content="x", content_type="text/plain")
    assert verify_offchain(envelope, other) is False


def test_envelope_json_round_trip():
    network = _network()
    envelope = sign_human_offchain(PRIV, network, content="x", content_type="text/plain")
    serialized = envelope_to_json(envelope)
    rehydrated = envelope_from_json(serialized)
    assert rehydrated.uid == envelope.uid
    assert verify_offchain(rehydrated, network) is True

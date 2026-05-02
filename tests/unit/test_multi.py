"""Multi-party EIP-712 sign + recover round-trip."""
from __future__ import annotations

from eth_account import Account
from eth_account.messages import encode_typed_data

from fidemark import (
    NetworkConfig,
    build_multi_party_claim,
    multi_party_claim_digest,
    sign_multi_party_claim,
)
from fidemark.networks import NetworkContracts, NetworkSchemas


def _network() -> NetworkConfig:
    return NetworkConfig(
        name="local",
        chain_id=31337,
        rpc_url="http://localhost:8545",
        contracts=NetworkContracts(
            eas="0x" + "ee" * 20,
            schema_registry="0x" + "5c" * 20,
            resolver="0x" + "33" * 20,
            multi_resolver="0x" + "44" * 20,
        ),
        schemas=NetworkSchemas(
            human="0x" + "ab" * 32,
            ai="0x" + "cd" * 32,
            multi="0x" + "ef" * 32,
        ),
    )


_DUMMY_ATTESTERS = ["0x" + "11" * 20, "0x" + "22" * 20]


def test_build_multi_party_claim_hashes_content():
    claim = build_multi_party_claim(
        content="hello",
        content_type="text/plain",
        created_at=1234,
        attesters=_DUMMY_ATTESTERS,
    )
    assert claim.content_hash.startswith("0x")
    assert claim.created_at == 1234
    assert claim.attesters == _DUMMY_ATTESTERS


def test_claim_digest_changes_when_attesters_change():
    network = _network()
    base = build_multi_party_claim(
        content="x",
        content_type="text/plain",
        created_at=1,
        attesters=_DUMMY_ATTESTERS,
    )
    swapped = build_multi_party_claim(
        content="x",
        content_type="text/plain",
        created_at=1,
        attesters=list(reversed(_DUMMY_ATTESTERS)),
    )
    assert multi_party_claim_digest(base, network) != multi_party_claim_digest(swapped, network)


def test_sign_multi_party_round_trip_recovers_signer():
    network = _network()
    account = Account.create()
    claim = build_multi_party_claim(
        content="content",
        content_type="text/plain",
        created_at=1700000000,
        attesters=[account.address, "0x" + "33" * 20],
    )
    slip = sign_multi_party_claim(account.key.hex(), claim, network)
    assert slip.signer == account.address

    digest_hex = multi_party_claim_digest(claim, network)
    assert digest_hex.startswith("0x")
    assert len(digest_hex) == 66

    # Recover the signer from the slip via the same typed data the signer used.
    typed = {
        "domain": {
            "name": "Fidemark MultiParty",
            "version": "1",
            "chainId": network.chain_id,
            "verifyingContract": network.contracts.multi_resolver,
        },
        "types": {
            "EIP712Domain": [
                {"name": "name", "type": "string"},
                {"name": "version", "type": "string"},
                {"name": "chainId", "type": "uint256"},
                {"name": "verifyingContract", "type": "address"},
            ],
            "MultiPartyClaim": [
                {"name": "contentHash", "type": "bytes32"},
                {"name": "contentType", "type": "string"},
                {"name": "createdAt", "type": "uint64"},
                {"name": "attesters", "type": "address[]"},
            ],
        },
        "primaryType": "MultiPartyClaim",
        "message": {
            "contentHash": claim.content_hash,
            "contentType": claim.content_type,
            "createdAt": claim.created_at,
            "attesters": claim.attesters,
        },
    }
    signable = encode_typed_data(full_message=typed)
    recovered = Account.recover_message(signable, signature=slip.signature)
    assert recovered.lower() == account.address.lower()

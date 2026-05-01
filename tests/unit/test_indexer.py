"""GraphQL indexer adapter unit coverage.

Mirrors the TS SDK's `indexer.test.ts`: stub a GraphqlClient so we can
exercise the dispatch + content-hash filter without RPC. A separate suite
proves Fidemark.verify_by_hash routes through the indexer when configured
and falls through to the event scan in `auto` mode on indexer errors.
"""
from __future__ import annotations

from typing import Any

import pytest

from fidemark import (
    Fidemark,
    NetworkConfig,
    indexer_verify_by_hash,
)
from fidemark.networks import NetworkContracts, NetworkSchemas

HUMAN_SCHEMA = "0x" + "ab" * 32
AI_SCHEMA = "0x" + "cd" * 32
CONTENT_HASH = "0x" + "11" * 32
OTHER_HASH = "0x" + "22" * 32


def _att(uid: str, schema: str, head_hash: str, time: int = 0) -> dict[str, Any]:
    """Compose a fake EAS GraphQL attestation. Only the fields the indexer
    adapter inspects matter; everything else is just round-trip filler.

    Real EAS GraphQL responses 0x-prefix the encoded `data` blob, so the
    fake mirrors that. The indexer adapter slices the first 66 chars
    (`0x` + 32 bytes hex) and compares case-insensitively to the requested
    content hash."""
    body = head_hash[2:] if head_hash.startswith("0x") else head_hash
    return {
        "id": uid,
        "schemaId": schema,
        "attester": "0x" + "00" * 20,
        "recipient": "0x" + "00" * 20,
        "time": time,
        "revocationTime": 0,
        "refUID": "0x" + "00" * 32,
        "data": "0x" + body + "ff" * 32,
    }


class _StubClient:
    """Records every call and returns canned responses keyed by schema."""

    def __init__(self, by_schema: dict[str, list[dict[str, Any]]]):
        self.by_schema = by_schema
        self.calls: list[dict[str, Any]] = []

    def query(self, body: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(body)
        schema = body["variables"]["schema"]
        return {"data": {"attestations": self.by_schema.get(schema, [])}}


def test_indexer_filters_by_content_hash_and_returns_uids_newest_first():
    client = _StubClient(
        by_schema={
            HUMAN_SCHEMA: [
                _att("0xaaa", HUMAN_SCHEMA, CONTENT_HASH[2:], time=200),
                _att("0xbbb", HUMAN_SCHEMA, OTHER_HASH[2:], time=100),
                _att("0xccc", HUMAN_SCHEMA, CONTENT_HASH[2:], time=300),
            ],
            AI_SCHEMA: [
                _att("0xddd", AI_SCHEMA, CONTENT_HASH[2:], time=150),
                _att("0xeee", AI_SCHEMA, OTHER_HASH[2:], time=250),
            ],
        }
    )
    uids = indexer_verify_by_hash(
        client=client,
        schemas={"human": HUMAN_SCHEMA, "ai": AI_SCHEMA},
        content_hash=CONTENT_HASH,
    )
    assert uids == ["0xccc", "0xaaa", "0xddd"]
    # Two queries: one per schema.
    assert len(client.calls) == 2


def test_indexer_restricts_to_one_schema_when_type_set():
    client = _StubClient(
        by_schema={
            HUMAN_SCHEMA: [_att("0xaaa", HUMAN_SCHEMA, CONTENT_HASH[2:], time=1)],
            AI_SCHEMA: [_att("0xbbb", AI_SCHEMA, CONTENT_HASH[2:], time=2)],
        }
    )
    uids = indexer_verify_by_hash(
        client=client,
        schemas={"human": HUMAN_SCHEMA, "ai": AI_SCHEMA},
        content_hash=CONTENT_HASH,
        type="ai",
    )
    assert uids == ["0xbbb"]
    assert len(client.calls) == 1
    assert client.calls[0]["variables"]["schema"] == AI_SCHEMA


def test_indexer_propagates_graphql_errors():
    class _ErrClient:
        def query(self, body):  # noqa: D401
            return {"errors": [{"message": "boom"}]}

    with pytest.raises(Exception, match="boom"):
        indexer_verify_by_hash(
            client=_ErrClient(),
            schemas={"human": HUMAN_SCHEMA, "ai": AI_SCHEMA},
            content_hash=CONTENT_HASH,
        )


def _local_network() -> NetworkConfig:
    return NetworkConfig(
        name="local",
        chain_id=31337,
        rpc_url="http://localhost:8545",
        contracts=NetworkContracts(
            eas="0x" + "ee" * 20,
            schema_registry="0x" + "5c" * 20,
            resolver="0x" + "33" * 20,
        ),
        schemas=NetworkSchemas(human=HUMAN_SCHEMA, ai=AI_SCHEMA),
    )


def test_default_mode_is_events_when_no_indexer_config():
    fid = Fidemark(network=_local_network(), private_key="0x" + "01" * 32)
    assert fid._indexer_mode == "events"
    assert fid._indexer_client is None


def test_passing_indexer_url_promotes_mode_to_auto():
    fid = Fidemark(
        network=_local_network(),
        private_key="0x" + "01" * 32,
        indexer_url="https://indexer.example/graphql",
    )
    assert fid._indexer_mode == "auto"
    assert fid._indexer_client is not None


def test_explicit_graphql_mode_with_custom_client_is_honored():
    client = _StubClient({})
    fid = Fidemark(
        network=_local_network(),
        private_key="0x" + "01" * 32,
        indexer="graphql",
        indexer_client=client,
    )
    assert fid._indexer_mode == "graphql"
    assert fid._indexer_client is client

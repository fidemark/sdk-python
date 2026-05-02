"""Network registry surface."""
from __future__ import annotations

import pytest

from fidemark import (
    NetworkConfig,
    get_network,
    register_network,
)
from fidemark.networks import NetworkContracts, NetworkSchemas


def test_unknown_network_raises():
    with pytest.raises(ValueError, match="Unknown network"):
        get_network("unknown")  # type: ignore[arg-type]


def test_base_sepolia_loads_bundled_artifact():
    # base-sepolia is live; the SDK ships its deployment artifact under
    # src/fidemark/deployments/base-sepolia.json, so get_network resolves it.
    cfg = get_network("base-sepolia")
    assert cfg.chain_id == 84532
    assert cfg.contracts.resolver.startswith("0x") and len(cfg.contracts.resolver) == 42
    assert cfg.schemas.human.startswith("0x") and len(cfg.schemas.human) == 66
    assert cfg.schemas.ai.startswith("0x") and len(cfg.schemas.ai) == 66


def test_undeployed_network_raises():
    # base mainnet has no bundled artifact yet, deploy is held until the
    # public test period closes. get_network must surface a clear error.
    with pytest.raises(ValueError, match="not yet deployed"):
        get_network("base")


def test_register_then_get_round_trip():
    cfg = NetworkConfig(
        name="local",
        chain_id=31337,
        rpc_url="http://localhost:8545",
        contracts=NetworkContracts(
            eas="0x" + "11" * 20,
            schema_registry="0x" + "22" * 20,
            resolver="0x" + "33" * 20,
        ),
        schemas=NetworkSchemas(human="0x" + "ab" * 32, ai="0x" + "cd" * 32),
    )
    register_network("local", cfg)
    got = get_network("local")
    assert got.chain_id == 31337
    assert got.contracts.resolver == "0x" + "33" * 20

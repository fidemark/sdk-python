"""Known Fidemark network registry.

Keeps RPC + EAS predeploy info per chain. Resolver and schema UIDs come
from per-network deployment artifacts (see `local.py`); until an artifact
is loaded for a public chain, the network is reported as not yet deployed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final, Literal

# EAS predeploy addresses on the OP Stack (Base + Base Sepolia).
OP_STACK_EAS: Final = "0x4200000000000000000000000000000000000021"
OP_STACK_SCHEMA_REGISTRY: Final = "0x4200000000000000000000000000000000000020"

NetworkName = Literal["local", "base-sepolia", "base"]


@dataclass
class NetworkContracts:
    eas: str
    schema_registry: str
    resolver: str
    multi_resolver: str | None = None
    pop_resolver: str | None = None
    world_id_verifier: str | None = None


@dataclass
class NetworkSchemas:
    human: str
    ai: str
    multi: str | None = None
    pop: str | None = None


@dataclass
class WorldIdConfig:
    app_id: str
    group_id: int
    is_mock: bool = False


@dataclass
class NetworkConfig:
    name: str
    chain_id: int
    rpc_url: str
    contracts: NetworkContracts
    schemas: NetworkSchemas
    deploy_block: int | None = None
    world_id: WorldIdConfig | None = None


_REGISTRY: dict[str, NetworkConfig] = {
    "base-sepolia": NetworkConfig(
        name="base-sepolia",
        chain_id=84532,
        rpc_url="https://sepolia.base.org",
        contracts=NetworkContracts(
            eas=OP_STACK_EAS,
            schema_registry=OP_STACK_SCHEMA_REGISTRY,
            resolver="",
        ),
        schemas=NetworkSchemas(human="", ai=""),
    ),
    "base": NetworkConfig(
        name="base",
        chain_id=8453,
        rpc_url="https://mainnet.base.org",
        contracts=NetworkContracts(
            eas=OP_STACK_EAS,
            schema_registry=OP_STACK_SCHEMA_REGISTRY,
            resolver="",
        ),
        schemas=NetworkSchemas(human="", ai=""),
    ),
}


def get_network(name: NetworkName) -> NetworkConfig:
    """Look up a network by name. Raises if it isn't deployed yet."""
    cfg = _REGISTRY.get(name)
    if cfg is None:
        known = ", ".join(_REGISTRY.keys())
        raise ValueError(f"Unknown network: {name}. Known: {known}")
    if not cfg.contracts.resolver or not cfg.schemas.human or not cfg.schemas.ai:
        deploy_target = "sepolia" if name == "base-sepolia" else name
        raise ValueError(
            f"Network {name} is not yet deployed. Contract addresses unset. "
            f"Run `npm run deploy:{deploy_target}` in sources/contracts "
            f"or call `load_deployment_artifact('{name}')` if the artifact exists."
        )
    return cfg


def register_network(name: NetworkName, config: NetworkConfig) -> None:
    """Inject a deployed network. Used by the artifact loader and tests."""
    _REGISTRY[name] = config

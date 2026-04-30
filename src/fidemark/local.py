"""Deployment artifact loader.

Loads `sources/contracts/deployments/<name>.json` and registers the resulting
network so `Fidemark(network="local")` works without manual wiring.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from fidemark.networks import (
    NetworkConfig,
    NetworkContracts,
    NetworkName,
    NetworkSchemas,
    WorldIdConfig,
    register_network,
)


def load_local_network(explicit_path: str | None = None) -> NetworkConfig:
    """Load `local.json` and register it as the `local` network."""
    return load_deployment_artifact("local", explicit_path)


def load_deployment_artifact(
    name: NetworkName,
    explicit_path: str | None = None,
) -> NetworkConfig:
    """Load any deployment artifact by network name.

    Resolution order: `explicit_path` -> `$FIDEMARK_DEPLOYMENT` ->
    walking up from cwd looking for `sources/contracts/deployments/<name>.json`.
    """
    file_path = explicit_path or os.environ.get("FIDEMARK_DEPLOYMENT") or _find_artifact(name)
    path = Path(file_path)
    if not path.is_file():
        if name == "local":
            hint = "Run `npm run dev:chain` in sources/contracts first."
        else:
            target = "sepolia" if name == "base-sepolia" else name
            hint = f"Run `npm run deploy:{target}` in sources/contracts first."
        raise FileNotFoundError(f'Deployment artifact for "{name}" not found at {path}. {hint}')

    raw = json.loads(path.read_text(encoding="utf-8"))

    contracts_raw = raw["contracts"]
    schemas_raw = raw["schemas"]
    contracts = NetworkContracts(
        eas=contracts_raw["eas"],
        schema_registry=contracts_raw["schemaRegistry"],
        resolver=contracts_raw["resolver"],
        multi_resolver=contracts_raw.get("multiResolver"),
        pop_resolver=contracts_raw.get("popResolver"),
        world_id_verifier=contracts_raw.get("worldIdVerifier"),
    )
    schemas = NetworkSchemas(
        human=schemas_raw["human"]["uid"],
        ai=schemas_raw["ai"]["uid"],
        multi=schemas_raw.get("multi", {}).get("uid") if "multi" in schemas_raw else None,
        pop=schemas_raw.get("pop", {}).get("uid") if "pop" in schemas_raw else None,
    )
    world_id = None
    if "worldId" in raw and raw["worldId"]:
        world_id = WorldIdConfig(
            app_id=raw["worldId"]["appId"],
            group_id=raw["worldId"]["groupId"],
            is_mock=raw["worldId"].get("isMock", False),
        )

    config = NetworkConfig(
        name=name,
        chain_id=raw["chainId"],
        rpc_url=raw["rpcUrl"],
        deploy_block=raw.get("deployBlock"),
        contracts=contracts,
        schemas=schemas,
        world_id=world_id,
    )
    register_network(name, config)
    return config


def _find_artifact(name: str) -> str:
    """Walk up from cwd up to 6 levels looking for the deployment file."""
    cwd = Path.cwd()
    for _ in range(6):
        candidate = cwd / "sources" / "contracts" / "deployments" / f"{name}.json"
        if candidate.is_file():
            return str(candidate)
        if cwd.parent == cwd:
            break
        cwd = cwd.parent
    return str(Path.cwd() / "sources" / "contracts" / "deployments" / f"{name}.json")

"""Deployment artifact loader."""
from __future__ import annotations

import json
import textwrap

import pytest

from fidemark import load_deployment_artifact


def _artifact_payload() -> dict:
    return {
        "network": "local",
        "chainId": 31337,
        "rpcUrl": "http://localhost:8545",
        "contracts": {
            "schemaRegistry": "0x" + "11" * 20,
            "eas": "0x" + "22" * 20,
            "resolver": "0x" + "33" * 20,
            "multiResolver": "0x" + "44" * 20,
            "popResolver": "0x" + "55" * 20,
            "worldIdVerifier": "0x" + "66" * 20,
        },
        "worldId": {"appId": "app_test", "groupId": 1, "isMock": True},
        "schemas": {
            "human": {"uid": "0x" + "aa" * 32, "definition": "..."},
            "ai": {"uid": "0x" + "bb" * 32, "definition": "..."},
            "multi": {"uid": "0x" + "cc" * 32, "definition": "..."},
            "pop": {"uid": "0x" + "dd" * 32, "definition": "..."},
        },
    }


def test_loader_round_trip(tmp_path):
    file = tmp_path / "local.json"
    file.write_text(json.dumps(_artifact_payload()))
    cfg = load_deployment_artifact("local", str(file))
    assert cfg.chain_id == 31337
    assert cfg.contracts.resolver.endswith("3333")
    assert cfg.contracts.multi_resolver is not None
    assert cfg.schemas.pop is not None
    assert cfg.world_id is not None
    assert cfg.world_id.is_mock is True


def test_loader_missing_file_message(tmp_path):
    with pytest.raises(FileNotFoundError, match="Deployment artifact"):
        load_deployment_artifact("local", str(tmp_path / "nope.json"))

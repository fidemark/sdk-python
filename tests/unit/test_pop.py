"""World ID action / nullifier helpers parity with TS + on-chain resolver."""
from __future__ import annotations

from eth_abi.packed import encode_packed
from eth_utils import keccak

from fidemark import (
    action_for_content,
    external_nullifier_for,
    hash_to_field,
    signal_hash_for,
)


def test_hash_to_field_matches_keccak_shifted_8():
    payload = b"hello"
    expected = int.from_bytes(keccak(payload), "big") >> 8
    assert hash_to_field(payload) == expected


def test_action_for_content_format():
    h = "0x" + "ab" * 32
    action = action_for_content(h)
    assert len(action) == 30
    assert action.startswith("f1")
    assert action[2:] == "ab" * 14


def test_action_for_content_lowercases_input():
    h = "0x" + "AB" * 32
    assert action_for_content(h) == action_for_content("0x" + "ab" * 32)


def test_external_nullifier_for_matches_packed_hash():
    app_id = "app_test_abc"
    h = "0x" + "11" * 32
    expected = hash_to_field(encode_packed(["string", "string"], [app_id, action_for_content(h)]))
    assert external_nullifier_for(app_id, h) == expected


def test_signal_hash_for_matches_packed_hash():
    h = "0x" + "22" * 32
    attester = "0x1111111111111111111111111111111111111111"
    expected = hash_to_field(bytes.fromhex(h[2:]) + bytes.fromhex(attester[2:]))
    assert signal_hash_for(h, attester) == expected

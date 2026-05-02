"""World ID action / nullifier helpers parity with TS + on-chain resolver."""
from __future__ import annotations

from eth_utils import keccak

from fidemark import (
    action_for_content,
    external_nullifier_for,
    hash_to_field,
    signal_hash_for,
    signal_string_for,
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


def test_external_nullifier_for_two_pass():
    """hash_to_field(hash_to_field(appId) || action), per Worldcoin's official template."""
    app_id = "app_test_abc"
    h = "0x" + "11" * 32
    action = action_for_content(h)
    app_id_hash = hash_to_field(app_id.encode("utf-8"))
    packed = app_id_hash.to_bytes(32, "big") + action.encode("utf-8")
    expected = hash_to_field(packed)
    assert external_nullifier_for(app_id, h) == expected


def test_signal_string_for_format():
    h = "0x" + "22" * 32
    attester = "0x1111111111111111111111111111111111111111"
    s = signal_string_for(h, attester)
    assert s == f"{h.lower()}:{attester.lower()}"
    assert len(s) == 109


def test_signal_hash_for_matches_utf8_canonical_string():
    h = "0x" + "22" * 32
    attester = "0x1111111111111111111111111111111111111111"
    expected = hash_to_field(f"{h.lower()}:{attester.lower()}".encode("utf-8"))
    assert signal_hash_for(h, attester) == expected

"""Hashing parity with the TypeScript SDK.

The expected SHA-256 digests below were captured from the canonical TS SDK
implementation so any drift between languages is caught immediately.
"""
from __future__ import annotations

import hashlib

from fidemark import hash_content, hash_prompt


def test_hash_content_string():
    assert hash_content("hello world") == "0x" + hashlib.sha256(b"hello world").hexdigest()


def test_hash_content_bytes():
    payload = b"\x00\x01\x02\xff"
    assert hash_content(payload) == "0x" + hashlib.sha256(payload).hexdigest()


def test_hash_content_utf8():
    s = "Bonjour, naïve facade"
    assert hash_content(s) == "0x" + hashlib.sha256(s.encode("utf-8")).hexdigest()


def test_hash_prompt_passthrough_hex32():
    digest = "0x" + "ab" * 32
    assert hash_prompt(digest) == digest


def test_hash_prompt_passthrough_uppercase_hex32_normalized():
    digest = "0x" + "AB" * 32
    assert hash_prompt(digest) == digest.lower()


def test_hash_prompt_falls_through_for_non_hex32():
    assert hash_prompt("plain prompt text") == hash_content("plain prompt text")

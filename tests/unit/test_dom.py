"""DOM canonicalization parity with the TypeScript SDK.

Reads the shared fixture file at sources/sdk/_fixtures/dom-canonicalization.json
and asserts that the Python SDK produces identical canonical text and hash
for every case. Any drift between languages must surface here.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from fidemark import (
    FIDEMARK_DOM_VERSION,
    canonicalize_dom,
    hash_region,
)

_FIXTURES_PATH = (
    Path(__file__).resolve().parents[3]
    / "_fixtures"
    / "dom-canonicalization.json"
)
_FIXTURES = json.loads(_FIXTURES_PATH.read_text(encoding="utf-8"))
_CASES = _FIXTURES["cases"]


def test_version_matches_shared_fixture():
    assert FIDEMARK_DOM_VERSION == _FIXTURES["version"]


@pytest.mark.parametrize("case", _CASES, ids=lambda c: c["name"])
def test_canonicalize_matches_fixture(case):
    assert canonicalize_dom(case["html"], case["selector"]) == case["canonical"]


@pytest.mark.parametrize("case", _CASES, ids=lambda c: c["name"])
def test_hash_matches_fixture(case):
    assert hash_region(case["html"], case["selector"]) == case["hash"]


def test_ignores_attribute_and_class_changes():
    a = '<article id="r"><p class="prose">A line.</p><p class="text-sm">Another line.</p></article>'
    b = '<article id="r" data-build="42"><p>A line.</p><p style="color:red">Another line.</p></article>'
    assert canonicalize_dom(a, "#r") == canonicalize_dom(b, "#r")


def test_excludes_data_fidemark_ignore():
    html = (
        '<article id="r"><p>Keep.</p>'
        '<div data-fidemark-ignore><p>Drop me.</p></div>'
        '<p>Keep too.</p></article>'
    )
    text = canonicalize_dom(html, "#r")
    assert "Drop me" not in text
    assert "Keep" in text and "Keep too" in text


def test_excludes_script_style_noscript_template():
    html = (
        '<article id="r">'
        '<script>alert("x")</script>'
        '<style>p{}</style>'
        '<noscript>nope</noscript>'
        '<template><p>tmpl</p></template>'
        '<p>only this</p>'
        '</article>'
    )
    assert canonicalize_dom(html, "#r") == "only this"


def test_collapses_internal_whitespace():
    html = '<p id="r">  a   \t b  \n  c  </p>'
    assert canonicalize_dom(html, "#r") == "a b c"


def test_nfc_normalizes_composed_vs_decomposed():
    composed = '<p id="r">café</p>'
    decomposed = '<p id="r">café</p>'
    assert canonicalize_dom(composed, "#r") == canonicalize_dom(decomposed, "#r")


def test_hash_region_format():
    out = hash_region('<p id="r">x</p>', "#r")
    assert out.startswith("0x")
    assert len(out) == 66
    assert all(c in "0123456789abcdef" for c in out[2:])


def test_unsupported_selector_raises():
    with pytest.raises(ValueError):
        canonicalize_dom('<p class="x">y</p>', ".x")


def test_missing_selector_raises():
    with pytest.raises(ValueError):
        canonicalize_dom('<p id="other">y</p>', "#missing")

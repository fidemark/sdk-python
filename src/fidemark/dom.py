"""Deterministic DOM canonicalization for region-level content attestations.

Mirrors :mod:`@fidemark/sdk` ``dom.ts`` exactly. Both publisher (compute
time) and verifier (browser at view time) call this on the same content to
derive identical bytes.

The rules are frozen and versioned via :data:`FIDEMARK_DOM_VERSION`. Any
change that would alter the canonical bytes for existing attestations
requires a version bump and a parallel migration; silent rule changes
break trust.

Rules (v1):
  1. Walk the subtree depth-first, producing a stream of "text" and
     "break" segments.
  2. Skip entirely: ``<script>``, ``<style>``, ``<noscript>``,
     ``<template>``, comments, and any element with
     ``[data-fidemark-ignore]`` (and its descendants).
  3. Text nodes contribute their raw value as a "text" segment.
  4. After exiting any block-level element (``BLOCK_TAGS``), emit one
     "break".
  5. Build the canonical string:
       a. For each text segment, replace runs of ASCII whitespace
          (space, tab, CR, LF, FF) with a single space.
       b. For each break segment, emit a literal ``"\\n"``.
       c. Concatenate, then collapse runs of ``"\\n"`` to a single
          ``"\\n"``.
       d. Trim each line of leading/trailing spaces.
       e. Drop leading and trailing blank lines.
       f. NFC-normalize the result.

Implemented on top of :mod:`html.parser` so the SDK does not require any
new system dependencies. ``canonicalize_dom`` accepts a raw HTML string
plus an optional ``#id`` selector. Use :func:`hash_region` for the
SHA-256 hex digest of the canonical bytes.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass, field
from html.parser import HTMLParser

FIDEMARK_DOM_VERSION = 1

BLOCK_TAGS = frozenset(
    {
        "br",
        "p",
        "div",
        "li",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "article",
        "section",
        "header",
        "footer",
        "blockquote",
        "pre",
        "table",
        "tr",
    }
)

SKIP_TAGS = frozenset({"script", "style", "noscript", "template"})

# HTML void elements that never have a closing tag.
_VOID_TAGS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)

_WS_RUN_RE = re.compile(r"[\t\n\r\f ]+")
_LINE_TRIM_RE = re.compile(r"^ +| +$", re.MULTILINE)
_BLANK_RUN_RE = re.compile(r"\n+")
_ID_SELECTOR_RE = re.compile(r"^#([A-Za-z][\w\-]*)$")


@dataclass
class _Node:
    tag: str = ""
    attrs: dict[str, str | None] = field(default_factory=dict)
    children: list["_Node | _Text"] = field(default_factory=list)
    parent: "_Node | None" = None


@dataclass
class _Text:
    value: str


class _TreeBuilder(HTMLParser):
    """Build a small DOM-like tree the canonicalizer can walk."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node(tag="#root")
        self._stack: list[_Node] = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = _Node(tag=tag, attrs=dict(attrs), parent=self._stack[-1])
        self._stack[-1].children.append(node)
        if tag not in _VOID_TAGS:
            self._stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = _Node(tag=tag, attrs=dict(attrs), parent=self._stack[-1])
        self._stack[-1].children.append(node)

    def handle_endtag(self, tag: str) -> None:
        # Close to the most recent matching tag; tolerate mis-nested input.
        for i in range(len(self._stack) - 1, 0, -1):
            if self._stack[i].tag == tag:
                del self._stack[i:]
                return

    def handle_data(self, data: str) -> None:
        self._stack[-1].children.append(_Text(value=data))

    def handle_comment(self, _data: str) -> None:
        # Comments are dropped per spec.
        return


def _find_by_id(root: _Node, target_id: str) -> _Node | None:
    if root.attrs.get("id") == target_id:
        return root
    for child in root.children:
        if isinstance(child, _Node):
            found = _find_by_id(child, target_id)
            if found is not None:
                return found
    return None


def _walk(node: _Node | _Text, segments: list[tuple[str, str]]) -> None:
    if isinstance(node, _Text):
        if node.value:
            segments.append(("text", node.value))
        return

    tag = node.tag.lower()
    if tag in SKIP_TAGS:
        return
    if "data-fidemark-ignore" in node.attrs:
        return

    for child in node.children:
        _walk(child, segments)

    if tag in BLOCK_TAGS:
        segments.append(("break", ""))


def _build_string(segments: list[tuple[str, str]]) -> str:
    parts: list[str] = []
    for kind, value in segments:
        if kind == "text":
            parts.append(_WS_RUN_RE.sub(" ", value))
        else:
            parts.append("\n")
    joined = "".join(parts)
    collapsed = _BLANK_RUN_RE.sub("\n", joined)
    trimmed = _LINE_TRIM_RE.sub("", collapsed)
    lines = trimmed.split("\n")
    start = 0
    end = len(lines)
    while start < end and lines[start] == "":
        start += 1
    while end > start and lines[end - 1] == "":
        end -= 1
    return unicodedata.normalize("NFC", "\n".join(lines[start:end]))


def _select_root(html: str, selector: str | None) -> _Node:
    builder = _TreeBuilder()
    builder.feed(html)
    builder.close()
    if selector is None:
        return builder.root
    match = _ID_SELECTOR_RE.match(selector)
    if not match:
        raise ValueError(
            f"unsupported selector: {selector!r}. Only '#id' is supported."
        )
    found = _find_by_id(builder.root, match.group(1))
    if found is None:
        raise ValueError(f"selector not found in HTML: {selector!r}")
    return found


def canonicalize_dom(html: str, selector: str | None = None) -> str:
    """Canonicalize an HTML region.

    Args:
        html: Raw HTML string.
        selector: Optional ``#id`` selector. If omitted, the entire HTML
            is treated as the region.

    Returns:
        Deterministic plain-text representation of the region.
    """
    root = _select_root(html, selector)
    segments: list[tuple[str, str]] = []
    _walk(root, segments)
    return _build_string(segments)


def hash_region(html: str, selector: str | None = None) -> str:
    """SHA-256 of the UTF-8 canonical bytes for a region.

    Returns a 0x-prefixed lowercase 32-byte hex digest.
    """
    text = canonicalize_dom(html, selector)
    return "0x" + hashlib.sha256(text.encode("utf-8")).hexdigest()

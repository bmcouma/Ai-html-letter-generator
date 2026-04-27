"""
Design Fingerprinting — Teklini Technologies
Detects visual repetition across generated letters.
Rejects outputs that are too similar to previous generations.
"""

import hashlib
import re
import json
from pathlib import Path

FINGERPRINT_STORE = Path("outputs/.fingerprints.json")
SIMILARITY_THRESHOLD = 0.82  # 82% similarity triggers rejection


def load_fingerprints() -> dict:
    if FINGERPRINT_STORE.exists():
        with open(FINGERPRINT_STORE, "r") as f:
            return json.load(f)
    return {}


def save_fingerprints(store: dict):
    FINGERPRINT_STORE.parent.mkdir(exist_ok=True)
    with open(FINGERPRINT_STORE, "w") as f:
        json.dump(store, f, indent=2)


def fingerprint_design(html: str) -> str:
    """
    Extracts and hashes the style signature of the HTML.
    Text content is stripped so only design decisions are fingerprinted.
    """
    normalized = _normalize_for_fingerprint(html)
    return hashlib.sha256(normalized.encode()).hexdigest()


def is_unique(html: str, store: dict, letter_id: str = None) -> tuple[bool, str]:
    """
    Returns (is_unique, fingerprint).
    Checks against stored fingerprints using both exact match and similarity.
    """
    fp = fingerprint_design(html)

    if fp in store:
        return False, fp

    # Soft similarity check using style token overlap
    style_tokens = _extract_style_tokens(html)
    for existing_id, data in store.items():
        if existing_id == letter_id:
            continue
        existing_tokens = set(data.get("tokens", []))
        if existing_tokens and style_tokens:
            overlap = len(style_tokens & existing_tokens) / max(len(style_tokens), len(existing_tokens))
            if overlap >= SIMILARITY_THRESHOLD:
                return False, fp

    return True, fp


def register_fingerprint(store: dict, letter_id: str, html: str, config_summary: str):
    """Adds a new fingerprint entry to the store."""
    fp = fingerprint_design(html)
    store[letter_id] = {
        "fingerprint": fp,
        "tokens": list(_extract_style_tokens(html)),
        "config_summary": config_summary,
    }
    return store


def _normalize_for_fingerprint(html: str) -> str:
    """Strips placeholder content and text, keeping only structural/style tokens."""
    # Remove placeholder tags
    html = re.sub(r"\{\{[^}]+\}\}", "", html)
    # Remove all text content (between tags)
    html = re.sub(r">([^<]{1,})<", "><", html)
    # Normalize whitespace
    html = re.sub(r"\s+", " ", html).strip()
    return html


def _extract_style_tokens(html: str) -> set:
    """Extracts CSS property-value pairs as a token set for similarity comparison."""
    tokens = set()

    # Extract inline styles
    inline = re.findall(r'style="([^"]*)"', html)
    for style_block in inline:
        pairs = style_block.split(";")
        for pair in pairs:
            pair = pair.strip()
            if ":" in pair:
                prop = pair.split(":")[0].strip()
                val = pair.split(":")[1].strip()
                tokens.add(f"{prop}:{val}")

    # Extract class names
    classes = re.findall(r'class="([^"]*)"', html)
    for cls in classes:
        tokens.update(cls.split())

    # Extract color values
    colors = re.findall(r"#[0-9a-fA-F]{3,6}", html)
    tokens.update(colors)

    return tokens

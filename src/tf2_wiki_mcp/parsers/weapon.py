"""Weapon-specific normalization on top of the generic infobox parser."""

from __future__ import annotations

import re
from typing import Any

from .infobox import parse_template, plain_value

WEAPON_TEMPLATE_NAMES = ("Item infobox", "Weapon infobox")

_NUMERIC_KEYS = {"ammo-loaded", "ammo-carried", "item-level"}
# Display-only params: 3D viewer frames, images, and the loadout-box flag.
_NOISE_KEY = re.compile(r"^(3d-|image|loadout$)")
_ATTRIBUTE_KEY = re.compile(r"^att-\d+-(positive|negative|neutral)$")


def extract_weapon_stats(wikitext: str) -> dict[str, Any] | None:
    """Parse a weapon page's infobox into a structured dict.

    Attributes come back as `{"effect", "markup"}`: their text lives in the
    wiki's {{attribute}} dictionary, so the caller expands `markup` via the API.
    Returns None if no recognizable item/weapon infobox is present.
    """
    params: dict[str, str] | None = None
    for name in WEAPON_TEMPLATE_NAMES:
        params = parse_template(wikitext, name)
        if params:
            break
    if not params:
        return None

    result: dict[str, Any] = {}
    attributes: list[dict[str, str]] = []
    for key, value in params.items():
        k = key.lower()
        if _NOISE_KEY.match(k) or not value:
            continue
        if m := _ATTRIBUTE_KEY.match(k):
            attributes.append({"effect": m.group(1), "markup": value})
        elif k in _NUMERIC_KEYS:
            result[k] = _coerce_number(plain_value(value))
        else:
            result[k] = plain_value(value)
    if attributes:
        result["attributes"] = attributes
    return result


def _coerce_number(value: str) -> Any:
    cleaned = re.sub(r"[,\s]", "", value)
    m = re.match(r"^-?\d+(?:\.\d+)?", cleaned)
    if not m:
        return value
    token = m.group(0)
    try:
        return int(token) if "." not in token else float(token)
    except ValueError:
        return value

"""{{Damage table}} -> structured damage, healing and timing data."""

from __future__ import annotations

from typing import Any

from .infobox import parse_template, plain_value

# Params set to "yes" that open a group; everything after one belongs to it
# until the next. Params before the first group are top-level.
_SECTIONS = {"damage": "damage", "healing": "healing", "function times": "function_times"}


def parse_damage_table(wikitext: str) -> dict[str, Any] | None:
    """Parse a weapon page's `{{Damage table}}`.

    Values stay strings with their units (`"0.625 s"`, `"11-105"`,
    `"6 / pellet"`), since many are ranges or carry qualifiers.
    Only the first table on the page is read; weapon pages carry one.
    Returns None if the page has no damage table.
    """
    params = parse_template(wikitext, "Damage table")
    if not params:
        return None
    result: dict[str, Any] = {}
    group: dict[str, Any] = result
    for raw_name, raw_value in params.items():
        name = " ".join(raw_name.split()).lower()
        value = plain_value(raw_value)
        if name in _SECTIONS:
            # A section flag is a header, never a stat. Anything but "yes"
            # (no, empty) closes the current group so stats can't leak into it.
            group = result.setdefault(_SECTIONS[name], {}) if value.lower() == "yes" else result
            continue
        if value:
            group[name] = value
    return result

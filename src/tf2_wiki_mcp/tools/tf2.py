"""Tier 2 TF2 domain-specific tools."""

from __future__ import annotations

import logging
from typing import Any, Literal

from fastmcp import FastMCP

from ..client import WikiClient, WikiError
from ..parsers.damage import parse_damage_table
from ..parsers.infobox import plain_value
from ..parsers.weapon import extract_weapon_stats

logger = logging.getLogger(__name__)

CLASS_CATEGORY = {
    "scout": "Category:Scout",
    "soldier": "Category:Soldier",
    "pyro": "Category:Pyro",
    "demoman": "Category:Demoman",
    "heavy": "Category:Heavy",
    "engineer": "Category:Engineer",
    "medic": "Category:Medic",
    "sniper": "Category:Sniper",
    "spy": "Category:Spy",
}

ClassName = Literal[
    "scout", "soldier", "pyro", "demoman", "heavy",
    "engineer", "medic", "sniper", "spy",
]


def register(mcp: FastMCP, client: WikiClient) -> None:
    @mcp.tool
    async def get_weapon_stats(weapon_name: str) -> dict[str, Any]:
        """Fetch a weapon page and return its structured stats.

        `stats` comes from the item infobox: slot, classes, ammo, reload style,
        release, and `attributes` (effect: positive/negative/neutral, text).
        `damage` comes from the page's damage table: base / ramp-up / fall-off /
        crit damage, healing rates, and `function_times` (attack interval,
        reload). Values keep their units, e.g. "0.625 s", "6 / pellet".
        """
        parse = await client.parse(weapon_name, prop="wikitext") or {}
        title = parse.get("title", weapon_name)
        wikitext = parse.get("wikitext") or ""
        stats = extract_weapon_stats(wikitext)
        damage = parse_damage_table(wikitext)
        if stats and stats.get("attributes"):
            attributes = stats["attributes"]
            markups = [a["markup"] for a in attributes]
            try:
                expanded = await client.expand_templates(markups, title=title)
            except WikiError:
                # Rendering is enrichment; keep the parsed stats and damage.
                logger.warning("Attribute expansion failed for %s", title, exc_info=True)
                expanded = markups
            stats["attributes"] = [
                {"effect": a["effect"], "text": plain_value(text)}
                for a, text in zip(attributes, expanded)
            ]
        return {
            "title": title,
            "stats": stats,
            "damage": damage,
            "found": stats is not None or damage is not None,
        }

    @mcp.tool
    async def list_class_loadout(class_name: ClassName) -> dict[str, Any]:
        """List all weapons for the given class.

        Intersects Category:<Class> with Category:Weapons on the wiki.
        """
        cat = CLASS_CATEGORY[class_name.lower()]
        data = await client.query(
            action="query",
            generator="categorymembers",
            gcmtitle=cat,
            gcmlimit=500,
            gcmtype="page",
            prop="categories",
            clcategories="Category:Weapons",
            cllimit=500,
        )
        pages = data.get("query", {}).get("pages", [])
        weapons = [
            p["title"]
            for p in pages
            if any(
                c.get("title") == "Category:Weapons" for c in p.get("categories", [])
            )
        ]
        return {
            "class": class_name,
            "category": cat,
            "weapons": sorted(weapons),
        }

    @mcp.tool
    async def get_cosmetic(name: str) -> dict[str, Any]:
        """Fetch a cosmetic item page and return its infobox params."""
        from ..parsers.infobox import parse_template

        parse = await client.parse(name, prop="wikitext") or {}
        wikitext = parse.get("wikitext") or ""
        params = parse_template(wikitext, "Item infobox")
        return {
            "title": parse.get("title", name),
            "infobox": params,
            "found": params is not None,
        }

    @mcp.tool
    async def list_event_items(event_name: str) -> dict[str, Any]:
        """List items added during a given TF2 event/update (e.g. 'Jungle Inferno Update', 'Smissmas 2023')."""
        category = f"Category:{event_name}"
        data = await client.query(
            action="query",
            list="categorymembers",
            cmtitle=category,
            cmlimit=200,
            cmtype="page",
        )
        members = data.get("query", {}).get("categorymembers", [])
        if not members:
            data = await client.query(
                action="query",
                list="search",
                srsearch=f'"{event_name}" items',
                srlimit=20,
            )
            return {
                "event": event_name,
                "source": "search_fallback",
                "items": [h["title"] for h in data.get("query", {}).get("search", [])],
            }
        return {
            "event": event_name,
            "category": category,
            "source": "category",
            "items": [m["title"] for m in members],
        }

    @mcp.tool
    async def get_patch_notes(update_name: str) -> dict[str, Any]:
        """Fetch patch notes for a named update or patch page (e.g. 'October 13, 2023 Patch', 'Jungle Inferno Update')."""
        page = await client.page_text(update_name)
        if page is None:
            return {"title": update_name, "notes": None, "found": False}
        return {"title": page["title"], "notes": page["text"], "found": True}

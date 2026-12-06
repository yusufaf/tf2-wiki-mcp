"""get_weapon_stats wiring, with the client's network calls stubbed out."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastmcp import Client

from tf2_wiki_mcp.client import WikiClient, WikiError
from tf2_wiki_mcp.server import build_server

DIRECT_HIT = (Path(__file__).parent / "fixtures" / "wikitext" / "direct_hit.txt").read_text(
    encoding="utf-8"
)


@pytest.fixture
def stub_parse(monkeypatch: pytest.MonkeyPatch) -> None:
    async def parse(self: WikiClient, page: str, **params: Any) -> dict[str, Any]:
        return {"title": "Direct Hit", "wikitext": DIRECT_HIT}

    monkeypatch.setattr(WikiClient, "parse", parse)


async def test_attributes_are_rendered_text(stub_parse: None, monkeypatch: pytest.MonkeyPatch):
    async def expand(self: WikiClient, snippets: list[str], *, title: str | None = None) -> list[str]:
        assert title == "Direct Hit"
        return [f"rendered {i}" for i, _ in enumerate(snippets)]

    monkeypatch.setattr(WikiClient, "expand_templates", expand)
    async with Client(build_server()) as client:
        data = (await client.call_tool("get_weapon_stats", {"weapon_name": "Direct Hit"})).data
    assert data["found"] is True
    assert data["stats"]["attributes"][0] == {"effect": "positive", "text": "rendered 0"}
    assert data["damage"]["damage"]["base"] == "112"


async def test_attribute_expansion_failure_keeps_stats_and_damage(
    stub_parse: None, monkeypatch: pytest.MonkeyPatch
):
    async def expand(self: WikiClient, snippets: list[str], *, title: str | None = None) -> list[str]:
        raise WikiError("maxlag: Waiting for a database server", code="maxlag")

    monkeypatch.setattr(WikiClient, "expand_templates", expand)
    async with Client(build_server()) as client:
        data = (await client.call_tool("get_weapon_stats", {"weapon_name": "Direct Hit"})).data
    assert data["found"] is True
    assert data["damage"]["damage"]["crit"] == "338"
    assert [a["effect"] for a in data["stats"]["attributes"]] == [
        "positive", "positive", "positive", "negative",
    ]
    assert all("{{" not in a["text"] for a in data["stats"]["attributes"])

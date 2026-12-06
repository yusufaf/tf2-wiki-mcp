"""Smoke: server constructs and registers the expected tool surface."""

from __future__ import annotations

import pytest

from tf2_wiki_mcp.server import build_server

EXPECTED_TOOLS = {
    "search_wiki",
    "get_page",
    "get_page_summary",
    "get_page_sections",
    "get_recent_changes",
    "get_weapon_stats",
    "list_class_loadout",
    "get_cosmetic",
    "list_event_items",
    "get_patch_notes",
}


async def test_server_exposes_all_ten_tools():
    mcp = build_server()
    tools = await mcp.list_tools()
    names = {t.name for t in tools}
    missing = EXPECTED_TOOLS - names
    assert not missing, f"missing tools: {missing}"


async def test_server_exposes_prompts_and_resource():
    mcp = build_server()
    prompts = await mcp.list_prompts()
    resources = await mcp.list_resources()
    prompt_names = {p.name for p in prompts}
    resource_uris = {str(r.uri) for r in resources}
    assert {"analyze_loadout", "compare_weapons"} <= prompt_names
    assert "tf2wiki://main" in resource_uris


@pytest.mark.live
async def test_live_search_smoke():
    """Real network hit — only runs with --live."""
    from fastmcp import Client

    mcp = build_server()
    async with Client(mcp) as client:
        result = await client.call_tool("search_wiki", {"query": "Scout", "limit": 3})
        data = result.data
        assert isinstance(data, list)
        assert len(data) > 0
        assert all("title" in hit for hit in data)


@pytest.mark.live
async def test_live_plain_text_tools_return_content():
    """Guards against the wiki silently ignoring a param (e.g. prop=extracts)."""
    from fastmcp import Client

    mcp = build_server()
    async with Client(mcp) as client:
        summary = (await client.call_tool("get_page_summary", {"title": "FaN"})).data
        assert summary["title"] == "Force-a-Nature"
        assert "Scout" in summary["summary"]

        notes = (
            await client.call_tool("get_patch_notes", {"update_name": "October 13, 2023 Patch"})
        ).data
        assert notes["found"] and "Fixed" in notes["notes"]

        missing = (await client.call_tool("get_page_sections", {"title": "Zzzz no such page"})).data
        assert missing["found"] is False


@pytest.mark.live
async def test_live_weapon_stats_have_damage_and_rendered_attributes():
    from fastmcp import Client

    mcp = build_server()
    async with Client(mcp) as client:
        data = (await client.call_tool("get_weapon_stats", {"weapon_name": "Direct Hit"})).data
        assert data["found"]
        assert data["damage"]["damage"]["base"] == "112"
        assert data["damage"]["function_times"]["attack interval"] == "0.8 s"
        texts = [a["text"] for a in data["stats"]["attributes"]]
        assert "+25% damage bonus" in texts
        assert not any("{{" in t for t in texts)

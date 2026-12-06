from __future__ import annotations

import logging
from typing import Any

import httpx
import pytest

from tf2_wiki_mcp.client import WikiClient, WikiError


def _client(payload: dict[str, Any], seen: list[httpx.Request] | None = None) -> WikiClient:
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        return httpx.Response(200, json=payload)

    return WikiClient(transport=httpx.MockTransport(handler))


async def test_parse_returns_none_for_missing_page():
    payload = {"error": {"code": "missingtitle", "info": "The page you specified doesn't exist."}}
    async with _client(payload) as client:
        assert await client.parse("Nope", prop="wikitext") is None


async def test_parse_raises_other_api_errors_with_code():
    async with _client({"error": {"code": "invalidtitle", "info": "Bad title"}}) as client:
        with pytest.raises(WikiError) as exc:
            await client.parse("<>", prop="wikitext")
    assert exc.value.code == "invalidtitle"


async def test_parse_follows_redirects():
    seen: list[httpx.Request] = []
    async with _client({"parse": {"title": "Force-a-Nature", "wikitext": "x"}}, seen) as client:
        parse = await client.parse("FaN", prop="wikitext")
    assert parse == {"title": "Force-a-Nature", "wikitext": "x"}
    assert seen[0].url.params["redirects"] == "1"


async def test_page_text_converts_html_and_limits_to_lead_section():
    seen: list[httpx.Request] = []
    payload = {"parse": {"title": "Scout", "text": "<p>Fast &amp; loud.</p>"}}
    async with _client(payload, seen) as client:
        page = await client.page_text("Scout", lead_only=True)
    assert page == {"title": "Scout", "text": "Fast & loud."}
    assert seen[0].url.params["section"] == "0"


async def test_api_warnings_are_logged(caplog: pytest.LogCaptureFixture):
    payload = {
        "warnings": {"query": {"warnings": 'Unrecognized value for parameter "prop": extracts.'}},
        "query": {"pages": []},
    }
    async with _client(payload) as client:
        with caplog.at_level(logging.WARNING, logger="tf2_wiki_mcp.client"):
            await client.query(action="query", prop="extracts", titles="Scout")
    assert "Unrecognized value" in caplog.text


async def test_expand_templates_batches_into_one_call_and_splits_in_order():
    def handler(request: httpx.Request) -> httpx.Response:
        text = request.url.params["text"]
        expanded = text.replace("{{a}}", "+25% damage bonus").replace("{{b}}", "-70% radius")
        return httpx.Response(200, json={"expandtemplates": {"wikitext": expanded}})

    seen: list[httpx.Request] = []

    def recording(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    async with WikiClient(transport=httpx.MockTransport(recording)) as client:
        parts = await client.expand_templates(["{{a}}", "{{b}}"], title="Direct Hit")
    assert parts == ["+25% damage bonus", "-70% radius"]
    assert len(seen) == 1
    assert seen[0].url.params["title"] == "Direct Hit"


async def test_expand_templates_raises_when_parts_cannot_be_split_back():
    async with _client({"expandtemplates": {"wikitext": "separator got eaten"}}) as client:
        with pytest.raises(WikiError):
            await client.expand_templates(["{{a}}", "{{b}}"])


async def test_expand_templates_skips_the_call_for_no_snippets():
    seen: list[httpx.Request] = []
    async with _client({}, seen) as client:
        assert await client.expand_templates([]) == []
    assert seen == []

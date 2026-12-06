"""Thin async wrapper around the TF2 Wiki's MediaWiki api.php."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

from . import __version__
from .parsers.html_text import html_to_text

API_URL = "https://wiki.teamfortress.com/w/api.php"
USER_AGENT = (
    f"tf2-wiki-mcp/{__version__} (https://github.com/yusufaf/tf2-wiki-mcp)"
)
DEFAULT_MAXLAG = 5
DEFAULT_TIMEOUT = 30.0
_EXPAND_SEP = "\n@@tf2-wiki-mcp-sep@@\n"


logger = logging.getLogger(__name__)


class WikiError(RuntimeError):
    """Raised when the MediaWiki API returns an error or is unreachable."""

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        self.code = code


class WikiClient:
    def __init__(
        self,
        api_url: str = API_URL,
        user_agent: str = USER_AGENT,
        maxlag: int = DEFAULT_MAXLAG,
        timeout: float = DEFAULT_TIMEOUT,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_url = api_url
        self._maxlag = maxlag
        self._client = httpx.AsyncClient(
            headers={"User-Agent": user_agent, "Accept": "application/json"},
            timeout=timeout,
            transport=transport,
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "WikiClient":
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()

    async def query(self, **params: Any) -> dict[str, Any]:
        """Call api.php with the given params; returns parsed JSON."""
        merged: dict[str, Any] = {
            "format": "json",
            "formatversion": "2",
            "maxlag": self._maxlag,
            **params,
        }
        for attempt in range(2):
            resp = await self._client.get(self._api_url, params=merged)
            if resp.status_code == 429 or resp.headers.get("Retry-After"):
                wait = float(resp.headers.get("Retry-After", "1"))
                await asyncio.sleep(min(wait, 10.0))
                if attempt == 0:
                    continue
            resp.raise_for_status()
            data = resp.json()
            if isinstance(data, dict) and "error" in data:
                err = data["error"]
                raise WikiError(
                    f"{err.get('code')}: {err.get('info')}", code=err.get("code")
                )
            if isinstance(data, dict) and data.get("warnings"):
                # MediaWiki ignores unknown params/values and only warns, which is
                # how a missing extension can make a tool return nothing silently.
                logger.warning("MediaWiki API warnings for %s: %s", params, data["warnings"])
            return data
        raise WikiError("MediaWiki API repeatedly asked us to back off")

    async def parse(self, page: str, **params: Any) -> dict[str, Any] | None:
        """`action=parse` a page, following redirects.

        Returns the `parse` object, or None if the page doesn't exist.
        """
        try:
            data = await self.query(action="parse", page=page, redirects=1, **params)
        except WikiError as e:
            if e.code == "missingtitle":
                return None
            raise
        return data.get("parse")

    async def page_text(self, page: str, *, lead_only: bool = False) -> dict[str, Any] | None:
        """Rendered page as plain text: `{"title", "text"}`, or None if missing.

        The TF2 Wiki has no TextExtracts extension, so this renders HTML via
        `action=parse` and converts it locally.
        """
        extra: dict[str, Any] = {"section": 0} if lead_only else {}
        parse = await self.parse(
            page,
            prop="text",
            disableeditsection=1,
            disablelimitreport=1,
            disabletoc=1,
            **extra,
        )
        if parse is None:
            return None
        return {"title": parse.get("title", page), "text": html_to_text(parse.get("text") or "")}

    async def expand_templates(self, snippets: list[str], *, title: str | None = None) -> list[str]:
        """Expand several wikitext snippets in one `action=expandtemplates` call.

        `title` sets the page context (`{{PAGENAME}}` etc.). Returns the expanded
        wikitext of each snippet, in order; raises WikiError if they can't be
        split back apart.
        """
        if not snippets:
            return []
        params: dict[str, Any] = {"title": title} if title else {}
        data = await self.query(
            action="expandtemplates",
            prop="wikitext",
            text=_EXPAND_SEP.join(snippets),
            **params,
        )
        expanded = data.get("expandtemplates", {}).get("wikitext", "")
        parts = expanded.split(_EXPAND_SEP)
        if len(parts) != len(snippets):
            raise WikiError(
                f"expandtemplates returned {len(parts)} parts for {len(snippets)} snippets"
            )
        return parts

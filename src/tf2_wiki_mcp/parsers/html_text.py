"""Rendered MediaWiki HTML -> readable plain text.

The TF2 Wiki doesn't run the TextExtracts extension, so `prop=extracts` is
silently ignored there. Plain text is produced from `action=parse` HTML instead.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser

_VOID = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "source", "track", "wbr",
}
_BLOCK = {
    "p", "div", "li", "dd", "dt", "tr", "table", "ul", "ol", "dl",
    "blockquote", "pre", "h1", "h2", "h3", "h4", "h5", "h6", "br",
}
_CELLS = {"td", "th"}
_CELL_SEP = "\x1f"
# {{Quotation}} renders its curly quotes as table cells of their own.
_DECORATIVE_CELLS = {"“", "”"}
_SKIP_TAGS = {"style", "script"}
_SKIP_IDS = {"right-sidebar", "toc"}
_SKIP_CLASSES = {
    "navbox", "noprint", "toc", "mw-editsection", "reference",
    "viewer-3d-container", "buttons-container-3d", "gallery", "thumb",
    "tfwiki-backpack-item", "mw-empty-elt", "collapsed",
}


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        # Skipped subtrees are tracked by counting only the tag name that opened
        # them, so stray end tags of other elements can't end the skip early.
        self._skip_tag: str | None = None
        self._skip_depth = 0
        self._cell_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self._skip_tag:
            if tag == self._skip_tag:
                self._skip_depth += 1
            return
        if tag not in _VOID and _should_skip(tag, dict(attrs)):
            self._skip_tag, self._skip_depth = tag, 1
            return
        if tag in _CELLS:
            if not self._cell_depth:
                self.parts.append(_CELL_SEP)
            self._cell_depth += 1
        elif tag in _BLOCK:
            self.parts.append(" " if self._cell_depth else "\n")
        if tag == "li" and not self._cell_depth:
            self.parts.append("- ")

    def handle_endtag(self, tag: str) -> None:
        if self._skip_tag:
            if tag == self._skip_tag:
                self._skip_depth -= 1
                if not self._skip_depth:
                    self._skip_tag = None
            return
        if tag in _VOID:
            return
        if tag in _CELLS:
            self._cell_depth = max(self._cell_depth - 1, 0)
        elif tag in _BLOCK and tag != "li":
            self.parts.append(" " if self._cell_depth else "\n")

    def handle_data(self, data: str) -> None:
        # Source newlines are layout, not content; structure comes from tags.
        if not self._skip_tag:
            self.parts.append(re.sub(r"\s+", " ", data))


def _should_skip(tag: str, attrs: dict[str, str | None]) -> bool:
    if tag in _SKIP_TAGS:
        return True
    if attrs.get("id") in _SKIP_IDS:
        return True
    classes = set((attrs.get("class") or "").split())
    return bool(classes & _SKIP_CLASSES)


def _clean_line(line: str) -> str:
    cells = (re.sub(r"[ \t\xa0]+", " ", c).strip() for c in line.split(_CELL_SEP))
    return " | ".join(c for c in cells if c and c not in _DECORATIVE_CELLS)


def html_to_text(html: str) -> str:
    """Convert a page's rendered HTML into compact plain text.

    Drops infobox sidebars, navboxes, galleries, the TOC and edit links; keeps
    prose, lists, headings and table rows (cells joined with " | ").
    """
    extractor = _TextExtractor()
    extractor.feed(html)
    extractor.close()
    text = "".join(extractor.parts)
    lines = [_clean_line(line) for line in text.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()

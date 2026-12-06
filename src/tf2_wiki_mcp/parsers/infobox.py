"""Generic {{Item infobox}} / template parameter extraction using mwparserfromhell."""

from __future__ import annotations

import calendar
import re

import mwparserfromhell
from mwparserfromhell.nodes import Template


def parse_template(wikitext: str, template_name: str) -> dict[str, str] | None:
    """Return the first matching template's named params as a dict of trimmed strings.

    Template name match is case-insensitive and underscore/space-insensitive.
    Returns None if no matching template is found.
    """
    code = mwparserfromhell.parse(wikitext)
    target = _normalize(template_name)
    for tmpl in code.filter_templates():
        if _normalize(str(tmpl.name)) == target:
            return {
                str(p.name).strip(): str(p.value).strip()
                for p in tmpl.params
                if not str(p.name).strip().isdigit() or str(p.value).strip()
            }
    return None


def plain_value(value: str) -> str:
    """Reduce one template param's wikitext to display text.

    `{{tooltip|10.5|Point blank}} / pellet` -> `10.5 (Point blank) / pellet`,
    `[[Projectiles|Projectile]]` -> `Projectile`,
    `<br>` -> `; `, refs and comments dropped.
    """
    code = mwparserfromhell.parse(value)
    # Templates and tags nest inside each other (a tooltip inside a <div>), and
    # only the top level is rewritten per pass, so peel until neither is left.
    for _ in range(5):
        tags = code.filter_tags(recursive=False)
        templates = code.filter_templates(recursive=False)
        if not tags and not templates:
            break
        for tag in tags:
            name = str(tag.tag).strip().lower()
            if name == "ref":
                code.remove(tag)
            elif name == "br":
                code.replace(tag, "; ")
            else:
                code.replace(tag, str(tag.contents or ""))
        for tmpl in templates:
            code.replace(tmpl, _resolve_template(tmpl))
        code = mwparserfromhell.parse(str(code))
    text = code.strip_code(normalize=True, collapse=True)
    return re.sub(r"\s+", " ", text).strip(" ;")


def _resolve_template(tmpl: Template) -> str:
    """Replace one template call with the text it stands for.

    Called by `plain_value` for every template in a param value, so it decides
    what a model sees for things like `{{tooltip|10.5|Point blank}}`,
    `{{common string|Explosive}}`, `{{used by|Soldier|Heavy|Medic}}` and
    `{{Patch name|12|17|2009}}`. Return wikitext; links in it are stripped later.
    """
    name = _normalize(str(tmpl.name))
    args = [str(p.value).strip() for p in tmpl.params if not p.showkey]
    args = [a for a in args if a]
    if name == "tooltip" and args:
        # A model can't hover, and the hover text often carries the condition
        # ("Target at 142.5% health or higher"), so keep it inline.
        return f"{args[0]} ({args[1]})" if len(args) > 1 else args[0]
    if name == "patch name" and len(args) >= 3 and args[0].isdigit():
        month = int(args[0])
        if 1 <= month <= 12:
            return f"{calendar.month_name[month]} {args[1]}, {args[2]} Patch"
    return ", ".join(args)


def _normalize(s: str) -> str:
    return s.strip().lower().replace("_", " ")

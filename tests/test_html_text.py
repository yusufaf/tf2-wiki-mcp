from __future__ import annotations

from pathlib import Path

from tf2_wiki_mcp.parsers.html_text import html_to_text

FIXTURES = Path(__file__).parent / "fixtures"


def test_rendered_weapon_page_keeps_prose_and_damage_table():
    html = (FIXTURES / "scattergun_rendered.html").read_text(encoding="utf-8")
    text = html_to_text(html)
    assert "The Scattergun is the default primary weapon for the Scout." in text
    assert "Base damage | 100% | 6 / pellet" in text
    assert "Attack interval | 0.625 s" in text
    assert "- The Scattergun can now break apart the Demoman's stickybombs." in text


def test_rendered_weapon_page_drops_sidebar_navboxes_and_3d_viewer():
    html = (FIXTURES / "scattergun_rendered.html").read_text(encoding="utf-8")
    text = html_to_text(html)
    assert "viewer-3d" not in text and "3D.jpg" not in text
    assert "Nameable" not in text  # infobox sidebar
    assert "Botkiller weapons Australium weapons" not in text  # navbox
    assert "“" not in text


def test_headings_are_marked_by_level():
    html = (FIXTURES / "scattergun_rendered.html").read_text(encoding="utf-8")
    assert "\n## Damage and function times\n" in html_to_text(html)
    assert html_to_text("<h3>Sub</h3><p>x</p>") == "### Sub\n\nx"


def test_collapsed_tables_and_galleries_are_kept():
    html = (
        '<table class="wikitable collapsible collapsed"><tr><td>Sun-on-a-Stick</td></tr></table>'
        '<ul class="gallery"><li>Macaw Masked</li></ul>'
    )
    text = html_to_text(html)
    assert "Sun-on-a-Stick" in text and "Macaw Masked" in text


def test_nested_lists_indent_without_blank_lines():
    html = "<ul><li>a<ul><li>a1</li><li>a2</li></ul></li><li>b</li></ul><p>x</p>"
    assert html_to_text(html) == "- a\n  - a1\n  - a2\n- b\n\nx"


def test_lone_quote_in_prose_is_kept():
    assert html_to_text("<p>“</p>") == "“"


def test_skip_survives_stray_end_tags_of_other_elements():
    html = '<table class="navbox"><tr><td>nav</p></div>more nav</td></tr></table><p>body</p>'
    assert html_to_text(html) == "body"


def test_nested_skipped_tags_of_same_name():
    html = '<div class="navbox"><div><div>x</div></div>y</div><p>after</p>'
    assert html_to_text(html) == "after"


def test_void_elements_inside_skip_do_not_unbalance():
    html = '<div id="toc"><img src="a.png"><br/>toc</div><p>a<br>b</p>'
    assert html_to_text(html) == "a\nb"


def test_lists_and_entities():
    html = "<ul><li>one &amp; two</li><li>three&#160;four</li></ul>"
    assert html_to_text(html) == "- one & two\n- three four"


def test_table_cells_flatten_block_children():
    html = "<table><tr><td><p>Label</p></td><td><div>Value</div></td><td></td></tr></table>"
    assert html_to_text(html) == "Label | Value"

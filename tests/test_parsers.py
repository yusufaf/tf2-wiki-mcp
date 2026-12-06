from __future__ import annotations

from pathlib import Path

import pytest

from tf2_wiki_mcp.parsers.damage import parse_damage_table
from tf2_wiki_mcp.parsers.infobox import parse_template, plain_value
from tf2_wiki_mcp.parsers.weapon import extract_weapon_stats

WIKITEXT = Path(__file__).parent / "fixtures" / "wikitext"


def _page(name: str) -> str:
    return (WIKITEXT / f"{name}.txt").read_text(encoding="utf-8")


def test_parse_template_extracts_named_params():
    params = parse_template(_page("scattergun"), "Item infobox")
    assert params is not None
    assert params["slot"] == "primary"
    assert params["ammo-loaded"] == "6"


def test_parse_template_case_insensitive():
    wikitext = "{{item_infobox|slot=primary}}"
    assert parse_template(wikitext, "Item infobox") == {"slot": "primary"}


def test_parse_template_returns_none_when_missing():
    assert parse_template("no template here", "Item infobox") is None


@pytest.mark.parametrize(
    ("wikitext", "expected"),
    [
        ("[[Projectiles|Projectile]]", "Projectile"),
        ("450 ([[Hammer unit]]s)", "450 (Hammer units)"),
        ("540 (Hammer units)<ref>tf_weapon_medigun.cpp:L468</ref>", "540 (Hammer units)"),
        ("8 s<!-- comment -->", "8 s"),
        ('<div style="float:left">100%:</div> 120', "100%: 120"),
        ("a<br/>b<br>c", "a; b; c"),
    ],
)
def test_plain_value_markup(wikitext: str, expected: str):
    assert plain_value(wikitext) == expected


@pytest.mark.parametrize(
    ("wikitext", "expected"),
    [
        ("{{common string|Explosive}}", "Explosive"),
        ("{{item kind|Rocket Launcher}}", "Rocket Launcher"),
        ("{{used by|Soldier|Heavy|Medic}}", "Soldier, Heavy, Medic"),
    ],
)
def test_plain_value_resolves_wrapper_templates_to_their_text(wikitext: str, expected: str):
    assert plain_value(wikitext) == expected


@pytest.mark.parametrize(
    ("wikitext", "expected"),
    [
        ("{{tooltip|10.5|Point blank}} / pellet", "10.5 (Point blank) / pellet"),
        ("{{Tooltip|8 s|8 full seconds}}", "8 s (8 full seconds)"),
        ("{{tooltip|300}}", "300"),
        ("{{Patch name|12|17|2009}}", "December 17, 2009 Patch"),
        ("{{Patch name|13|1|2009}}", "13, 1, 2009"),
    ],
)
def test_plain_value_tooltips_keep_hover_text_and_patch_names_render(wikitext: str, expected: str):
    assert plain_value(wikitext) == expected


def test_damage_table_keeps_tooltip_conditions_and_multi_value_rows():
    medi_gun = parse_damage_table(_page("medi_gun"))
    assert medi_gun is not None
    assert "142.5% health or higher" in medi_gun["function_times"]["charge fill speed"]
    huntsman = parse_damage_table(_page("huntsman"))
    assert huntsman is not None
    assert huntsman["damage"]["base"] == "0% (0% charge): 50; 100%: 120"


def test_damage_table_hitscan_groups_damage_and_function_times():
    table = parse_damage_table(_page("scattergun"))
    assert table is not None
    assert table["type"] == "Hitscan"
    assert table["damagetype"] == "Bullet"
    assert table["damage"]["base"] == "6 / pellet"
    assert table["damage"]["point blank"] == "11-105"
    assert table["damage"]["pellet count"] == "10"
    assert table["function_times"] == {
        "attack interval": "0.625 s",
        "reload first": "0.7 s",
        "reload more": "0.5 s",
    }


def test_damage_table_projectile_with_wrapped_values():
    table = parse_damage_table(_page("direct_hit"))
    assert table is not None
    assert table["type"] == "Projectile"
    assert table["damagetype"] == "Explosive"
    assert table["damage"]["base"] == "112"
    assert table["damage"]["crit"] == "338"


def test_damage_table_healing_weapon_has_no_damage_group():
    table = parse_damage_table(_page("medi_gun"))
    assert table is not None
    assert "damage" not in table
    assert table["healing"]["heal combat"] == "24 / s"
    assert table["function_times"]["beamdisconnect"] == "540 (Hammer units)"


def test_damage_table_returns_none_without_table():
    assert parse_damage_table("{{Item infobox|type=hat}}") is None


def test_weapon_stats_drop_display_noise_and_keep_attribute_markup():
    stats = extract_weapon_stats(_page("direct_hit"))
    assert stats is not None
    assert not [k for k in stats if k.startswith("3d-") or k.startswith("image")]
    assert stats["used-by"] == "Soldier"
    assert stats["ammo-loaded"] == 4
    assert stats["ammo-carried"] == 20
    assert [a["effect"] for a in stats["attributes"]] == [
        "positive", "positive", "positive", "negative",
    ]
    assert stats["attributes"][0]["markup"] == "{{attribute|DamageDone_Positive|25}}"


def test_extract_weapon_stats_returns_none_without_infobox():
    assert extract_weapon_stats("just prose, no template") is None


def test_damage_table_section_flag_set_to_no_closes_the_group():
    wikitext = (
        "{{Damage table\n| type = Melee\n| damage = yes\n| base = 40\n"
        "| healing = no\n| note = top-level again\n| function times = yes\n"
        "| attack interval = 0.8 s\n}}"
    )
    assert parse_damage_table(wikitext) == {
        "type": "Melee",
        "damage": {"base": "40"},
        "note": "top-level again",
        "function_times": {"attack interval": "0.8 s"},
    }


def test_weapon_numeric_fields_keep_qualifiers():
    stats = extract_weapon_stats(
        "{{Item infobox|type=weapon|ammo-loaded={{tooltip|6|+2 with attribute}}|ammo-carried=32}}"
    )
    assert stats is not None
    assert stats["ammo-loaded"] == "6 (+2 with attribute)"
    assert stats["ammo-carried"] == 32

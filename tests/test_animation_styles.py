import json

import pytest

from services.animation_styles import (
    STYLES,
    decode_planner_reply,
    editable_defaults,
    list_styles,
    resolve_style,
    template_duration,
    validate_spec,
)


def test_catalog_lists_distinct_styles_and_marks_unadapted_examples_unavailable():
    styles = {style["id"]: style for style in list_styles()}

    assert len(STYLES) == len(styles) == 15
    assert styles["zach-d-films"]["aliases"] == ["zach-3d-films"]
    assert styles["zach-d-films"]["supported"] is False
    assert styles["stick-figure"]["supported"] is False


@pytest.mark.parametrize(
    "style_id",
    [style.id for style in STYLES if style.supported],
)
def test_each_enabled_style_accepts_its_bundled_defaults(style_id):
    defaults = editable_defaults(style_id)
    if style_id == "map-route":
        defaults.update(destination="Harbor to Hill", minutes=12, distance=3.4)
    elif style_id == "graph":
        defaults.update(label="Visitors", values=[12, 18, 24], labels=["Jan", "Feb", "Mar"])

    assert validate_spec(style_id, defaults)
    assert template_duration(style_id, defaults) > 0


def test_vox_world_data_is_fixed_and_cannot_be_overridden():
    defaults = editable_defaults("vox")
    merged = validate_spec("vox", defaults)

    assert merged["world"]
    with pytest.raises(ValueError, match="cannot be overridden"):
        validate_spec("vox", {**defaults, "world": {}})


def test_validation_rejects_unknown_style_fields_and_non_finite_numbers():
    defaults = editable_defaults("anthropic")

    with pytest.raises(ValueError, match="fields this template cannot render"):
        validate_spec("anthropic", {**defaults, "script": "arbitrary code"})
    with pytest.raises(ValueError, match="non-finite"):
        validate_spec("map-route", {
            **editable_defaults("map-route"),
            "destination": "A place",
            "minutes": 10,
            "distance": float("nan"),
        })
    with pytest.raises(ValueError, match="not available"):
        validate_spec("stick-figure", {})


def test_planner_reply_requires_template_fields_and_storyboard():
    defaults = editable_defaults("anthropic")
    payload = {
        "render_fields": defaults,
        "storyboard": [
            {"title": "Arrival", "visual": "A traveler crosses the plain.", "caption": "Begin."},
            {"title": "Journey", "visual": "The horizon opens.", "caption": "Keep going."},
        ],
    }

    fields, storyboard = decode_planner_reply(
        "```json\n" + json.dumps(payload) + "\n```",
        "anthropic",
    )

    assert fields["title"] == defaults["title"]
    assert len(storyboard) == 2
    assert resolve_style("zach-3d-films").id == "zach-d-films"


def test_planner_rejects_malformed_reply():
    with pytest.raises(ValueError, match="invalid animation plan"):
        decode_planner_reply("not json", "anthropic")
    with pytest.raises(ValueError, match="incomplete animation plan"):
        decode_planner_reply('{"unrelated": true}', "anthropic")


def test_planner_reply_normalizes_single_beat_and_extra_keys_from_local_model():
    payload = {
        "style_id": "anthropic",
        "storyboard": [
            {"title": "Only Beat", "visual": "A quiet room."},
        ],
    }

    fields, storyboard = decode_planner_reply(
        "Here is the plan:\n" + json.dumps(payload),
        "anthropic",
    )

    assert fields == editable_defaults("anthropic")
    assert len(storyboard) == 2
    assert storyboard[0]["caption"] == "A quiet room."


def test_planner_reply_accepts_top_level_template_fields_and_beat_aliases():
    payload = {
        "title": "Mountain Route",
        "beats": [
            {"title": "Start", "visual": "Trailhead at dawn.", "caption": "Begin."},
            {"title": "Summit", "visual": "Ridge view.", "caption": "Arrive."},
        ],
    }

    fields, storyboard = decode_planner_reply(json.dumps(payload), "anthropic")

    assert fields["title"] == "Mountain Route"
    assert len(storyboard) == 2

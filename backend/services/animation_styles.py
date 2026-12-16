"""Catalog and safe access to the vendored, template-backed animation styles."""
from __future__ import annotations

import copy
import importlib.util
import io
import json
import math
import sys
from contextlib import redirect_stdout
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from types import ModuleType
from typing import Any


VENDOR_ROOT = (
    Path(__file__).resolve().parents[1]
    / "resources"
    / "animation"
    / "vendor"
    / "claude-animation-skills"
)
KIT_ROOT = VENDOR_ROOT / "kit"
SKILLS_ROOT = VENDOR_ROOT / "skills"


@dataclass(frozen=True)
class AnimationStyle:
    id: str
    name: str
    folder: str | None
    aliases: tuple[str, ...] = ()
    unavailable_reason: str | None = None

    @property
    def supported(self) -> bool:
        return self.folder is not None


STYLES = (
    AnimationStyle("ps2", "PS2 Animation", "ps2"),
    AnimationStyle("sims", "Sims Animation", "sims"),
    AnimationStyle("roblox", "Roblox Animation", "roblox"),
    AnimationStyle("anthropic", "Anthropic-style Animation", "anthropic"),
    AnimationStyle("vox", "Vox Paper Collage", "vox"),
    AnimationStyle("low-poly", "Low Poly 3D", "low-poly"),
    AnimationStyle("minecraft", "Minecraft Voxel", "minecraft"),
    AnimationStyle(
        "zach-d-films",
        "3D Cartoon Explainer",
        None,
        aliases=("zach-3d-films",),
        unavailable_reason="example_specific_engine",
    ),
    AnimationStyle("kurzgesagt", "Kurzgesagt Animation", "kurzgesagt"),
    AnimationStyle("dan-koe", "Dan Koe Animation", "dan-koe"),
    AnimationStyle(
        "stick-figure",
        "Stick Figure Animation",
        None,
        unavailable_reason="example_specific_engine",
    ),
    AnimationStyle("map-route", "3D Map Route", "map-route"),
    AnimationStyle("breakdown", "Breakdown Animation", "breakdown"),
    AnimationStyle("graph", "Graph Animation", "graph"),
    AnimationStyle(
        "minimalistic-graphics",
        "Minimalistic Graphics Animation",
        "minimalistic-graphics",
    ),
)

_STYLE_LOOKUP = {
    key: style
    for style in STYLES
    for key in (style.id, *style.aliases)
}
_JSON_LIMITS = {"depth": 6, "items": 120, "text": 600}
_FIELD_SHAPES = {
    ("map-route", "destination"): "",
    ("map-route", "minutes"): 0.0,
    ("map-route", "distance"): 0.0,
    ("graph", "values"): [0.0, 0.0],
    ("graph", "labels"): [""],
    ("graph", "final"): 0.0,
}


def list_styles() -> list[dict[str, Any]]:
    return [
        {
            "id": style.id,
            "name": style.name,
            "aliases": list(style.aliases),
            "supported": style.supported,
            "unavailable_reason": style.unavailable_reason,
        }
        for style in STYLES
    ]


def resolve_style(style_id: str) -> AnimationStyle:
    style = _STYLE_LOOKUP.get(style_id)
    if style is None:
        raise ValueError("Unknown animation style.")
    return style


@lru_cache(maxsize=len(STYLES))
def _load_builder(style_id: str) -> ModuleType:
    style = resolve_style(style_id)
    if not style.supported or style.folder is None:
        raise ValueError("This style does not have a supported template renderer.")

    kit_path = str(KIT_ROOT)
    if kit_path not in sys.path:
        sys.path.insert(0, kit_path)

    builder_path = SKILLS_ROOT / style.folder / "build.py"
    module_name = f"animestudio_animation_builder_{style.folder.replace('-', '_')}"
    spec = importlib.util.spec_from_file_location(module_name, builder_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load the {style.name} template builder.")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def editable_defaults(style_id: str) -> dict[str, Any]:
    defaults = copy.deepcopy(_load_builder(style_id).DEFAULTS)
    # Vox's world geometry is a fixed, bundled template asset, not model input.
    defaults.pop("world", None)
    return defaults


def validate_spec(style_id: str, values: Any) -> dict[str, Any]:
    style = resolve_style(style_id)
    if not style.supported:
        raise ValueError("This animation style is not available for generation yet.")
    if not isinstance(values, dict):
        raise ValueError("The animation plan did not contain valid template fields.")

    builder = _load_builder(style_id)
    defaults = copy.deepcopy(builder.DEFAULTS)
    if "world" in defaults:
        defaults["world"] = copy.deepcopy(defaults["world"])
    if "world" in values:
        raise ValueError("The template's bundled world data cannot be overridden.")
    unknown = set(values) - (set(defaults) - {"world"})
    if unknown:
        raise ValueError("The animation plan contained fields this template cannot render.")

    merged = defaults
    for key, value in values.items():
        if key == "world":
            raise ValueError("The template's bundled world data cannot be overridden.")
        _validate_json(value)
        if style_id == "graph" and key == "final" and value is None:
            merged[key] = value
            continue
        expected = _FIELD_SHAPES.get((style_id, key), defaults[key])
        _validate_shape(value, expected, key)
        if style_id == "map-route" and key in {"minutes", "distance"} and value <= 0:
            raise ValueError(f"Template field {key} must be a positive number.")
        if style_id == "map-route" and key == "destination" and not value.strip():
            raise ValueError("The route destination cannot be empty.")
        merged[key] = value

    checker = getattr(builder, "check", None)
    if callable(checker):
        try:
            with redirect_stdout(io.StringIO()):
                checker(merged)
        except SystemExit as exc:
            detail = exc.code if isinstance(exc.code, str) else "Invalid template fields."
            raise ValueError(detail) from exc
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Invalid fields for {style.name}: {exc}") from exc
    return merged


def _validate_shape(value: Any, default: Any, path: str) -> None:
    if default is None:
        return
    if isinstance(default, bool):
        valid = isinstance(value, bool)
    elif isinstance(default, int):
        valid = isinstance(value, int) and not isinstance(value, bool)
    elif isinstance(default, float):
        valid = isinstance(value, (int, float)) and not isinstance(value, bool)
    elif isinstance(default, str):
        valid = isinstance(value, str)
    elif isinstance(default, list):
        valid = isinstance(value, list)
        if valid and default:
            for index, item in enumerate(value):
                expected = default[min(index, len(default) - 1)]
                _validate_shape(item, expected, f"{path}[{index}]")
    elif isinstance(default, dict):
        valid = isinstance(value, dict)
    else:
        valid = type(value) is type(default)
    if not valid:
        raise ValueError(f"Invalid value type for template field {path}.")


def _validate_json(value: Any, *, depth: int = 0, count: list[int] | None = None) -> None:
    if count is None:
        count = [0]
    count[0] += 1
    if count[0] > _JSON_LIMITS["items"] or depth > _JSON_LIMITS["depth"]:
        raise ValueError("The animation plan is too large.")
    if isinstance(value, str):
        if len(value) > _JSON_LIMITS["text"]:
            raise ValueError("A template field exceeds the supported text length.")
        return
    if isinstance(value, list):
        for item in value:
            _validate_json(item, depth=depth + 1, count=count)
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str) or len(key) > 80:
                raise ValueError("The animation plan contains an invalid field name.")
            _validate_json(item, depth=depth + 1, count=count)
        return
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("The animation plan contains a non-finite number.")
    if value is None or isinstance(value, (bool, int, float)):
        return
    raise ValueError("The animation plan contains an unsupported value.")


def builder_path(style_id: str) -> Path:
    style = resolve_style(style_id)
    if not style.supported or style.folder is None:
        raise ValueError("This animation style is not available for generation yet.")
    return SKILLS_ROOT / style.folder / "build.py"


def template_duration(style_id: str, spec: dict[str, Any]) -> float:
    """Duration used by the upstream builders, including their variable-length styles."""
    fixed = {
        "anthropic": 4.4,
        "breakdown": 4.2,
        "graph": 4.0,
        "kurzgesagt": 4.0,
        "low-poly": 4.8,
        "map-route": 4.0,
        "minecraft": 4.0,
        "ps2": 4.4,
        "roblox": 4.4,
        "sims": 4.4,
        "vox": 4.4,
    }
    if style_id == "dan-koe":
        return 0.3 + (spec["depth"] - 1) * 0.25 + 0.27 + 1.43
    if style_id == "minimalistic-graphics":
        steps = spec["steps"]
        step = min(0.5, max(0.3, 1.6 / (steps - 1)))
        return 0.42 + step * (steps - 2) + 0.58 + 1.6
    return fixed[style_id]


def public_fields(style_id: str) -> dict[str, Any]:
    """Small, static defaults suitable for the planner prompt and UI."""
    defaults = editable_defaults(style_id)
    # This is bounded JSON built from the reviewed templates; it excludes
    # paths, builder controls, and Vox's bundled map geometry.
    return defaults


def _extract_json_object(reply: str) -> str:
    candidate = reply.strip()
    if candidate.startswith("```"):
        candidate = candidate.strip("`").removeprefix("json").strip()
    if not candidate.startswith("{"):
        start = candidate.find("{")
        end = candidate.rfind("}")
        if start != -1 and end > start:
            candidate = candidate[start : end + 1]
    return candidate


def decode_planner_reply(reply: str, style_id: str) -> tuple[dict[str, Any], list[dict[str, str]]]:
    candidate = _extract_json_object(reply)
    try:
        payload = json.loads(candidate)
    except (TypeError, ValueError) as exc:
        raise ValueError("The local animation model returned an invalid animation plan.") from exc
    if not isinstance(payload, dict):
        raise ValueError("The local animation model returned an incomplete animation plan.")
    defaults = editable_defaults(style_id)
    storyboard_aliases = ("storyboard", "beats", "scenes", "story_beats", "plan")
    raw_storyboard = next((payload[k] for k in storyboard_aliases if isinstance(payload.get(k), list)), None)
    raw_fields = payload.get("render_fields")
    top_level_fields = {k: v for k, v in payload.items() if k in defaults}
    if not isinstance(raw_fields, dict) and raw_storyboard is None and not top_level_fields:
        raise ValueError("The local animation model returned an incomplete animation plan.")

    candidate_fields = raw_fields if isinstance(raw_fields, dict) else top_level_fields
    if candidate_fields:
        filtered_fields = {k: v for k, v in candidate_fields.items() if k in defaults}
        merged_fields = {**defaults, **filtered_fields}
        try:
            render_fields = validate_spec(style_id, merged_fields)
        except ValueError:
            render_fields = validate_spec(style_id, defaults)
    else:
        render_fields = validate_spec(style_id, defaults)

    normalized: list[dict[str, str]] = []
    if isinstance(raw_storyboard, list):
        for idx, beat in enumerate(raw_storyboard[:5], start=1):
            if not isinstance(beat, dict):
                continue
            title = str(beat.get("title") or f"Scene {idx}").strip()[:240]
            visual = str(beat.get("visual") or title).strip()[:240]
            caption = str(beat.get("caption") or visual).strip()[:240]
            if title and visual and caption:
                normalized.append({"title": title, "visual": visual, "caption": caption})

    if not normalized:
        style_name = resolve_style(style_id).name
        normalized = [
            {"title": "Opening", "visual": f"{style_name} opening scene.", "caption": "Opening scene."},
            {"title": "Closing", "visual": f"{style_name} closing scene.", "caption": "Closing scene."},
        ]
    elif len(normalized) == 1:
        first = normalized[0]
        normalized.append(
            {
                "title": "Continuation",
                "visual": first["visual"],
                "caption": first["caption"],
            }
        )

    return render_fields, normalized

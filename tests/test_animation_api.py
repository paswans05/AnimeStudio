from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from api.routers import animation


@pytest.mark.asyncio
async def test_animation_generation_requires_confirmation_of_active_provider(monkeypatch):
    provider = SimpleNamespace(id="openai", display_name="OpenAI", local=False)
    monkeypatch.setattr(animation, "renderer_environment", lambda: ({}, "chrome"))
    monkeypatch.setattr(animation, "_configured_provider", lambda: (provider, None))
    added = []

    async def add_task(*args, **kwargs):
        added.append((args, kwargs))

    monkeypatch.setattr(animation.task_manager, "add_task", add_task)
    request = animation.AnimationGenerateRequest(
        style_id="anthropic",
        prompt="A traveler crosses a quiet plain.",
        confirmed_provider_id="ollama",
    )

    with pytest.raises(HTTPException) as exc_info:
        await animation.start_animation_generation(request)

    assert exc_info.value.status_code == 409
    assert not added


@pytest.mark.asyncio
async def test_animation_generation_queues_only_after_provider_confirmation(monkeypatch):
    provider = SimpleNamespace(id="openai", display_name="OpenAI", local=False)
    monkeypatch.setattr(animation, "renderer_environment", lambda: ({}, "chrome"))
    monkeypatch.setattr(animation, "_configured_provider", lambda: (provider, None))
    added = []

    async def add_task(*args, **kwargs):
        added.append((args, kwargs))

    monkeypatch.setattr(animation.task_manager, "add_task", add_task)
    request = animation.AnimationGenerateRequest(
        style_id="anthropic",
        prompt="  A traveler crosses a quiet plain.  ",
        confirmed_provider_id="openai",
    )

    result = await animation.start_animation_generation(request)

    assert result["task_id"].startswith("animation_")
    assert added[0][0][1] == "animation_generate"
    assert added[0][0][4:7] == (
        "anthropic",
        "A traveler crosses a quiet plain.",
        "openai",
    )
    assert added[0][1]["meta"]["style_id"] == "anthropic"


@pytest.mark.asyncio
async def test_animation_sample_preview_queues_template_fields_without_provider(monkeypatch):
    monkeypatch.setattr(animation, "renderer_environment", lambda: ({}, "chrome"))
    monkeypatch.setattr(
        animation,
        "_configured_provider",
        lambda: pytest.fail("Sample previews must not inspect or contact an AI provider."),
    )
    added = []

    async def add_task(*args, **kwargs):
        added.append((args, kwargs))

    monkeypatch.setattr(animation.task_manager, "add_task", add_task)

    result = await animation.start_animation_style_preview("graph")

    assert result["task_id"].startswith("animation_")
    assert added[0][0][1] == "animation_preview"
    assert added[0][0][4:7] == ("graph", None, None)
    assert added[0][1]["sample_fields"]["values"]
    assert added[0][1]["meta"] == {"style_id": "graph", "preview": True}


@pytest.mark.asyncio
async def test_unadapted_style_cannot_start_a_preview(monkeypatch):
    monkeypatch.setattr(animation, "renderer_environment", lambda: ({}, "chrome"))

    with pytest.raises(HTTPException) as exc_info:
        await animation.start_animation_style_preview("stick-figure")

    assert exc_info.value.status_code == 422

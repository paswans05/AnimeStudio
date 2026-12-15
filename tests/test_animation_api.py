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


@pytest.mark.asyncio
async def test_animation_generation_forwards_target_duration(monkeypatch):
    provider = SimpleNamespace(id="ollama", display_name="Ollama", local=True)
    added = []

    async def fake_add_task(*args, **kwargs):
        added.append((args, kwargs))

    monkeypatch.setattr(animation, "_configured_provider", lambda: (provider, None))
    monkeypatch.setattr(animation, "renderer_environment", lambda: ({}, "chrome"))
    monkeypatch.setattr(animation.task_manager, "add_task", fake_add_task)

    result = await animation.start_animation_generation(
        animation.AnimationGenerateRequest(
            style_id="kurzgesagt",
            prompt="Stars glowing in space.",
            confirmed_provider_id="ollama",
            target_duration=6.5,
        )
    )

    assert result["task_id"].startswith("animation_")
    assert added[0][1]["target_duration"] == 6.5


def test_delete_animation_job_removes_cached_files_and_store_entry(monkeypatch, tmp_path):
    job_id = "animation_" + "a" * 32
    job_dir = tmp_path / "animations" / job_id
    job_dir.mkdir(parents=True)
    (job_dir / "output.mp4").write_bytes(b"mp4")

    deleted_ids = []
    cancelled_ids = []
    monkeypatch.setattr(animation, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(animation.task_manager, "cancel_task", lambda jid: cancelled_ids.append(jid) or False)
    monkeypatch.setattr(animation.job_store, "delete", lambda jid: deleted_ids.append(jid))

    res = animation.delete_animation_job(job_id)

    assert res == {"deleted": True}
    assert not job_dir.exists()
    assert cancelled_ids == [job_id]
    assert deleted_ids == [job_id]

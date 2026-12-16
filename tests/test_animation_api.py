import pytest
from fastapi import HTTPException

from api.routers import animation


@pytest.mark.asyncio
async def test_animation_generation_rejects_non_local_planner_confirmation(monkeypatch):
    monkeypatch.setattr(animation, "renderer_environment", lambda: ({}, "chrome"))
    monkeypatch.setattr(animation.animation_local_model, "is_model_installed", lambda: True)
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


@pytest.mark.asyncio
async def test_animation_status_lists_wan_provider(monkeypatch):
    monkeypatch.setattr(animation, "renderer_status", lambda: {"available": True, "reason": None, "browser": "chrome"})
    monkeypatch.setattr(animation, "wan_renderer_status", lambda: {"available": True, "reason": None, "ffmpeg": "ffmpeg"})
    monkeypatch.setattr(animation.animation_local_model, "is_model_installed", lambda: False)
    monkeypatch.setattr(
        animation.animation_local_model,
        "wan_status",
        lambda: {
            "id": animation.animation_local_model.WAN_PROVIDER_ID,
            "name": animation.animation_local_model.WAN_DISPLAY_NAME,
            "local": True,
            "ready": True,
            "selected_quant": "Q4_K_M",
            "installed_quants": ["Q4_K_M"],
            "quants": [],
            "reason": None,
        },
    )

    status = animation.get_animation_status()
    provider_ids = [item["id"] for item in status["providers"]]
    assert animation.animation_local_model.PROVIDER_ID in provider_ids
    assert animation.animation_local_model.WAN_PROVIDER_ID in provider_ids


@pytest.mark.asyncio
async def test_animation_generation_accepts_wan_gguf_model(monkeypatch):
    added = []

    async def fake_add_task(*args, **kwargs):
        added.append((args, kwargs))

    monkeypatch.setattr(animation, "wan_renderer_environment", lambda: "ffmpeg")
    monkeypatch.setattr(animation.animation_local_model, "is_wan_installed", lambda quant=None: quant == "Q5_K_M")
    monkeypatch.setattr(animation.task_manager, "add_task", fake_add_task)

    result = await animation.start_animation_generation(
        animation.AnimationGenerateRequest(
            style_id="kurzgesagt",
            prompt="A comet passes Jupiter.",
            confirmed_provider_id=animation.animation_local_model.WAN_PROVIDER_ID,
            model_id=animation.animation_local_model.WAN_PROVIDER_ID,
            quant="Q5_K_M",
        )
    )

    assert result["task_id"].startswith("animation_")
    assert added[0][1]["model_id"] == animation.animation_local_model.WAN_PROVIDER_ID
    assert added[0][1]["quant"] == "Q5_K_M"


@pytest.mark.asyncio
async def test_animation_generation_rejects_missing_wan_quant(monkeypatch):
    monkeypatch.setattr(animation, "wan_renderer_environment", lambda: "ffmpeg")
    monkeypatch.setattr(animation.animation_local_model, "is_wan_installed", lambda quant=None: False)
    monkeypatch.setattr(
        animation.animation_local_model,
        "validate_wan_model",
        lambda quant=None: (False, "Wan 2.1 (Q4_K_M) is not downloaded.", None),
    )

    with pytest.raises(HTTPException) as exc_info:
        await animation.start_animation_generation(
            animation.AnimationGenerateRequest(
                style_id="kurzgesagt",
                prompt="A comet passes Jupiter.",
                confirmed_provider_id=animation.animation_local_model.WAN_PROVIDER_ID,
                model_id=animation.animation_local_model.WAN_PROVIDER_ID,
                quant="Q4_K_M",
            )
        )

    assert exc_info.value.status_code == 409
    assert "not downloaded" in exc_info.value.detail
    assert not added


@pytest.mark.asyncio
async def test_animation_generation_queues_only_after_provider_confirmation(monkeypatch):
    monkeypatch.setattr(animation, "renderer_environment", lambda: ({}, "chrome"))
    monkeypatch.setattr(animation.animation_local_model, "is_model_installed", lambda: True)
    added = []

    async def add_task(*args, **kwargs):
        added.append((args, kwargs))

    monkeypatch.setattr(animation.task_manager, "add_task", add_task)
    request = animation.AnimationGenerateRequest(
        style_id="anthropic",
        prompt="  A traveler crosses a quiet plain.  ",
        confirmed_provider_id=animation.animation_local_model.PROVIDER_ID,
    )

    result = await animation.start_animation_generation(request)

    assert result["task_id"].startswith("animation_")
    assert added[0][0][1] == "animation_generate"
    assert added[0][0][4:7] == (
        "anthropic",
        "A traveler crosses a quiet plain.",
        animation.animation_local_model.PROVIDER_ID,
    )
    assert added[0][1]["meta"]["style_id"] == "anthropic"


@pytest.mark.asyncio
async def test_animation_sample_preview_queues_template_fields_without_provider(monkeypatch):
    monkeypatch.setattr(animation, "renderer_environment", lambda: ({}, "chrome"))
    monkeypatch.setattr(
        animation.animation_local_model,
        "is_model_installed",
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
    added = []

    async def fake_add_task(*args, **kwargs):
        added.append((args, kwargs))

    monkeypatch.setattr(animation.animation_local_model, "is_model_installed", lambda: True)
    monkeypatch.setattr(animation, "renderer_environment", lambda: ({}, "chrome"))
    monkeypatch.setattr(animation.task_manager, "add_task", fake_add_task)

    result = await animation.start_animation_generation(
        animation.AnimationGenerateRequest(
            style_id="kurzgesagt",
            prompt="Stars glowing in space.",
            confirmed_provider_id=animation.animation_local_model.PROVIDER_ID,
            target_duration=6.5,
        )
    )

    assert result["task_id"].startswith("animation_")
    assert added[0][1]["target_duration"] == 6.5


@pytest.mark.asyncio
async def test_animation_generation_requires_downloaded_local_model(monkeypatch):
    monkeypatch.setattr(animation, "renderer_environment", lambda: ({}, "chrome"))
    monkeypatch.setattr(animation.animation_local_model, "is_model_installed", lambda: False)

    with pytest.raises(HTTPException) as exc_info:
        await animation.start_animation_generation(
            animation.AnimationGenerateRequest(
                style_id="kurzgesagt",
                prompt="Stars glowing in space.",
                confirmed_provider_id=animation.animation_local_model.PROVIDER_ID,
            )
        )

    assert exc_info.value.status_code == 409


@pytest.mark.asyncio
async def test_animation_status_lists_wan_provider(monkeypatch):
    monkeypatch.setattr(animation, "renderer_status", lambda: {"available": True, "reason": None, "browser": "chrome"})
    monkeypatch.setattr(animation, "wan_renderer_status", lambda: {"available": True, "reason": None, "ffmpeg": "ffmpeg"})
    monkeypatch.setattr(animation.animation_local_model, "is_model_installed", lambda: False)
    monkeypatch.setattr(
        animation.animation_local_model,
        "wan_status",
        lambda: {
            "id": animation.animation_local_model.WAN_PROVIDER_ID,
            "name": animation.animation_local_model.WAN_DISPLAY_NAME,
            "local": True,
            "ready": True,
            "selected_quant": "Q4_K_M",
            "installed_quants": ["Q4_K_M"],
            "quants": [],
            "reason": None,
        },
    )

    status = animation.get_animation_status()
    provider_ids = [item["id"] for item in status["providers"]]
    assert animation.animation_local_model.PROVIDER_ID in provider_ids
    assert animation.animation_local_model.WAN_PROVIDER_ID in provider_ids


@pytest.mark.asyncio
async def test_animation_generation_accepts_wan_gguf_model(monkeypatch):
    added = []

    async def fake_add_task(*args, **kwargs):
        added.append((args, kwargs))

    monkeypatch.setattr(animation, "wan_renderer_environment", lambda: "ffmpeg")
    monkeypatch.setattr(animation.animation_local_model, "is_wan_installed", lambda quant=None: quant == "Q5_K_M")
    monkeypatch.setattr(animation.task_manager, "add_task", fake_add_task)

    result = await animation.start_animation_generation(
        animation.AnimationGenerateRequest(
            style_id="kurzgesagt",
            prompt="A comet passes Jupiter.",
            confirmed_provider_id=animation.animation_local_model.WAN_PROVIDER_ID,
            model_id=animation.animation_local_model.WAN_PROVIDER_ID,
            quant="Q5_K_M",
        )
    )

    assert result["task_id"].startswith("animation_")
    assert added[0][1]["model_id"] == animation.animation_local_model.WAN_PROVIDER_ID
    assert added[0][1]["quant"] == "Q5_K_M"


@pytest.mark.asyncio
async def test_animation_generation_rejects_missing_wan_quant(monkeypatch):
    monkeypatch.setattr(animation, "wan_renderer_environment", lambda: "ffmpeg")
    monkeypatch.setattr(animation.animation_local_model, "is_wan_installed", lambda quant=None: False)
    monkeypatch.setattr(
        animation.animation_local_model,
        "validate_wan_model",
        lambda quant=None: (False, "Wan 2.1 (Q4_K_M) is not downloaded.", None),
    )

    with pytest.raises(HTTPException) as exc_info:
        await animation.start_animation_generation(
            animation.AnimationGenerateRequest(
                style_id="kurzgesagt",
                prompt="A comet passes Jupiter.",
                confirmed_provider_id=animation.animation_local_model.WAN_PROVIDER_ID,
                model_id=animation.animation_local_model.WAN_PROVIDER_ID,
                quant="Q4_K_M",
            )
        )

    assert exc_info.value.status_code == 409
    assert "not downloaded" in exc_info.value.detail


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


def test_parse_render_progress_extracts_percent_fraction_and_detail():
    from services.animation_generation import _parse_render_progress

    pct, detail = _parse_render_progress("Rendering frame 60/120", 25)
    assert pct == 60
    assert detail == "Rendering frame 60/120"

    pct2, detail2 = _parse_render_progress("Encoding 80% complete", pct)
    assert pct2 == 81
    assert detail2 == "Encoding 80% complete"

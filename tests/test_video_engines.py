import pytest
from fastapi import HTTPException

from api.routers import animation
from services import animation_local_model, video_engines


class _DummyTaskManager:
    def is_cancelled(self, _job_id: str) -> bool:
        return False


def test_four_engines_are_registered_with_shared_interface():
    for tier, cls in (
        ("fast", video_engines.ProgrammaticAnimationEngine),
        ("balanced", video_engines.MotionGraphicsEngine),
        ("quality", video_engines.AIVideoEngine),
        ("max", video_engines.HybridCloudEngine),
    ):
        engine = video_engines.get_video_engine(tier)
        assert isinstance(engine, video_engines.VideoEngine)
        assert isinstance(engine, cls)
        assert engine.tier == tier


def test_hardware_aware_tier_recommendation_low_end_and_high_end(monkeypatch):
    monkeypatch.delenv("ANIMESTUDIO_CLOUD_VIDEO_URL", raising=False)
    monkeypatch.setattr(animation_local_model, "is_wan_installed", lambda: False)

    assert video_engines.recommend_video_tier({"cuda_available": False, "vram_total_gb": 0.0, "ram_total_gb": 4.0}) == "fast"
    assert video_engines.recommend_video_tier({"cuda_available": True, "vram_total_gb": 4.0, "ram_total_gb": 8.0}) == "balanced"

    monkeypatch.setattr(animation_local_model, "is_wan_installed", lambda: True)
    assert video_engines.recommend_video_tier({"cuda_available": True, "vram_total_gb": 16.0, "ram_total_gb": 32.0}) == "quality"

    monkeypatch.setenv("ANIMESTUDIO_CLOUD_VIDEO_URL", "https://gpu.example.com")
    assert video_engines.recommend_video_tier({"cuda_available": True, "vram_total_gb": 16.0, "ram_total_gb": 32.0}) == "max"


def test_fast_and_balanced_validate_without_diffusion_models(monkeypatch):
    monkeypatch.setattr(video_engines.animation_renderer, "renderer_environment", lambda: ({}, "chrome"))
    for tier in ("fast", "balanced"):
        ok, reason = video_engines.get_video_engine(tier).validate()
        assert ok is True
        assert reason is None


def test_quality_validates_local_model_or_cloud(monkeypatch):
    monkeypatch.delenv("ANIMESTUDIO_CLOUD_VIDEO_URL", raising=False)
    monkeypatch.setattr(animation_local_model, "validate_wan_model", lambda _q=None: (False, "Wan 2.1 (Q4_K_M) is not downloaded.", None))
    ok, reason = video_engines.get_video_engine("quality").validate()
    assert ok is False
    assert "not downloaded" in (reason or "")

    monkeypatch.setattr(animation_local_model, "validate_wan_model", lambda _q=None: (True, None, object()))
    monkeypatch.setattr(video_engines.animation_renderer, "wan_renderer_environment", lambda: "ffmpeg")
    ok, reason = video_engines.get_video_engine("quality").validate()
    assert ok is True
    assert reason is None


def test_max_cloud_engine_validates_api_configuration(monkeypatch):
    monkeypatch.delenv("ANIMESTUDIO_CLOUD_VIDEO_URL", raising=False)
    ok, reason = video_engines.get_video_engine("max").validate()
    assert ok is False
    assert "ANIMESTUDIO_CLOUD_VIDEO_URL" in (reason or "")

    monkeypatch.setenv("ANIMESTUDIO_CLOUD_VIDEO_URL", "https://gpu.example.com")
    ok, reason = video_engines.get_video_engine("max").validate()
    assert ok is True
    assert reason is None


@pytest.mark.asyncio
async def test_animation_api_dispatches_tier_and_rejects_unconfigured_max(monkeypatch):
    monkeypatch.delenv("ANIMESTUDIO_CLOUD_VIDEO_URL", raising=False)
    with pytest.raises(HTTPException) as exc_info:
        await animation.start_animation_generation(
            animation.AnimationGenerateRequest(
                style_id="kurzgesagt",
                prompt="A rocket launches at dusk.",
                confirmed_provider_id="hybrid-cloud",
                tier="max",
            )
        )
    assert exc_info.value.status_code == 409

    added = []
    monkeypatch.setattr(video_engines.animation_renderer, "renderer_environment", lambda: ({}, "chrome"))
    monkeypatch.setattr(animation.task_manager, "add_task", lambda *a, **kw: added.append((a, kw)) or __import__("asyncio").sleep(0))
    res = await animation.start_animation_generation(
        animation.AnimationGenerateRequest(
            style_id="kurzgesagt",
            prompt="A rocket launches at dusk.",
            confirmed_provider_id="programmatic",
            tier="fast",
        )
    )
    assert res["task_id"].startswith("animation_")
    assert added[0][1]["meta"]["tier"] == "fast"

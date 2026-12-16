import pytest
from fastapi import HTTPException

from api.routers.setup import models as setup_models
from services import video_model_packs


def _fake_hw(*, vram_total_gb=4.0, ram_total_gb=8.0, cuda=True):
    return {
        "os": "win32",
        "arch": "AMD64",
        "is_windows_x64": True,
        "nvidia_gpu": cuda,
        "cuda_available": cuda,
        "gpu_model": "NVIDIA GeForce RTX 3050 Laptop GPU" if cuda else None,
        "vram_total_gb": vram_total_gb,
        "vram_free_gb": vram_total_gb,
        "ram_total_gb": ram_total_gb,
        "ram_free_gb": ram_total_gb,
        "disk_free_gb": 120.0,
        "device_label": "Windows x64 + CUDA" if cuda else "Windows x64",
    }


def test_video_pack_four_tiers_and_4gb_vram_8gb_ram_compatibility(monkeypatch):
    monkeypatch.delenv("ANIMESTUDIO_CLOUD_VIDEO_URL", raising=False)
    monkeypatch.setattr(video_model_packs, "detect_video_hardware", lambda: _fake_hw(vram_total_gb=4.0, ram_total_gb=8.0, cuda=True))
    monkeypatch.setattr(video_model_packs, "get_active_video_pack", lambda: None)
    monkeypatch.setattr(video_model_packs.animation_local_model, "is_wan_installed", lambda _q=None: False)

    fast = video_model_packs.get_video_pack_state("fast")
    assert fast["hardware"]["device_label"] == "Windows x64 + CUDA"
    assert fast["models"][0]["id"] == "programmatic-animation-engine"
    assert fast["models"][0]["compatible"] is True
    assert fast["models"][0]["requires_download"] is False

    balanced = video_model_packs.get_video_pack_state("balanced")
    assert balanced["models"][0]["id"] == "motion-graphics-engine"
    assert balanced["models"][0]["compatible"] is True
    assert balanced["models"][0]["requires_download"] is False

    quality = video_model_packs.get_video_pack_state("quality")
    by_id = {m["id"]: m for m in quality["models"]}
    assert by_id["samuelchristlie/Wan2.1-T2V-1.3B-GGUF:Q4_K_M"]["compatible"] is True
    assert by_id["samuelchristlie/Wan2.1-T2V-1.3B-GGUF:Q5_K_M"]["compatible"] is False
    assert "6.0 GB VRAM" in by_id["samuelchristlie/Wan2.1-T2V-1.3B-GGUF:Q5_K_M"]["compatibility_reason"]

    max_pack = video_model_packs.get_video_pack_state("max")
    assert max_pack["models"][0]["id"] == "hybrid-cloud-ai-studio"
    assert max_pack["models"][0]["installed"] is False
    assert max_pack["models"][0]["is_cloud"] is True
    assert max_pack["models"][0]["compatible"] is False


def test_video_pack_cpu_only_marks_wan_incompatible(monkeypatch):
    monkeypatch.setattr(video_model_packs, "detect_video_hardware", lambda: _fake_hw(vram_total_gb=None, ram_total_gb=16.0, cuda=False))
    monkeypatch.setattr(video_model_packs.animation_local_model, "is_wan_installed", lambda _q=None: False)
    monkeypatch.setattr(video_model_packs, "get_active_video_pack", lambda: None)

    quality = video_model_packs.get_video_pack_state("quality")
    assert all(m["compatible"] is False for m in quality["models"])
    assert "CUDA" in quality["models"][0]["compatibility_reason"]


def test_video_pack_activation_persists_without_touching_tts_prefs(monkeypatch):
    stored = {}
    monkeypatch.delenv("ANIMESTUDIO_CLOUD_VIDEO_URL", raising=False)
    monkeypatch.setattr(video_model_packs, "detect_video_hardware", lambda: _fake_hw(vram_total_gb=4.0, ram_total_gb=8.0, cuda=True))
    monkeypatch.setattr(video_model_packs.animation_local_model, "is_wan_installed", lambda q=None: q == "Q4_K_M")
    monkeypatch.setattr(video_model_packs.prefs, "get", lambda k, d=None: stored.get(k, d))
    monkeypatch.setattr(video_model_packs.prefs, "set_", lambda k, v: stored.__setitem__(k, v))

    active = video_model_packs.activate_video_pack("quality")
    assert active["tier"] == "quality"
    assert active["quant"] == "Q4_K_M"
    assert stored[video_model_packs.VIDEO_PACK_PREF_KEY] == active
    assert "performance_profile" not in stored

    with pytest.raises(ValueError):
        video_model_packs.activate_video_pack("max")


def test_video_pack_router_endpoints(monkeypatch):
    monkeypatch.setattr(video_model_packs, "detect_video_hardware", lambda: _fake_hw(vram_total_gb=4.0, ram_total_gb=8.0, cuda=True))
    monkeypatch.setattr(video_model_packs.animation_local_model, "is_wan_installed", lambda _q=None: False)
    monkeypatch.setattr(video_model_packs.prefs, "get", lambda _k, d=None: d)
    monkeypatch.setattr(video_model_packs.prefs, "set_", lambda _k, _v: None)

    state = setup_models.get_video_pack(tier="balanced")
    assert state["tier"] == "balanced"
    res = setup_models.activate_video_pack_endpoint({"tier": "balanced"})
    assert res["active"]["tier"] == "balanced"

    with pytest.raises(HTTPException) as exc_info:
        setup_models.activate_video_pack_endpoint({"tier": "unknown"})
    assert exc_info.value.status_code == 422

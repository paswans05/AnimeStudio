"""Video model pack registry, hardware compatibility, and activation state."""
from __future__ import annotations

import platform as _platform
import shutil
import sys
from typing import Any

from core import prefs
from core.gpu_inventory import detect_host_gpus
from services import animation_local_model, memory_budget
from services.model_catalogue import (
    KNOWN_MODELS,
    hf_cache_dir,
    model_key,
    package_cache_usage,
    shares_repo,
)
from services.performance_budget import TIERS

VIDEO_PACK_PREF_KEY = "video_pack_active"

_VIDEO_PACK_SPECS: tuple[dict[str, Any], ...] = (
    {
        "id": "programmatic-animation-engine",
        "name": "Programmatic Animation Engine (HTML/SVG/GSAP)",
        "description": "Lightweight 2D prompt-to-animation, stick figures, text, shapes & MP4 export. No diffusion models required.",
        "category": "video",
        "engine": "ProgrammaticAnimationEngine",
        "profiles": ("fast",),
        "download_url": "",
        "file_size_gb": 0.0,
        "installed_size_gb": 0.0,
        "required_vram_gb": 0.0,
        "required_ram_gb": 4.0,
        "cuda_compatible": True,
        "supports_text_to_video": True,
        "requires_download": False,
        "is_cloud": False,
        "format": "html/gsap",
        "license": "MIT",
    },
    {
        "id": "motion-graphics-engine",
        "name": "Motion Graphics Engine (GSAP + Three.js + HyperFrames)",
        "description": "Timeline-based 2D/3D motion graphics, kinetic typography, charts, and camera movements.",
        "category": "video",
        "engine": "MotionGraphicsEngine",
        "profiles": ("balanced",),
        "download_url": "",
        "file_size_gb": 0.0,
        "installed_size_gb": 0.0,
        "required_vram_gb": 0.0,
        "required_ram_gb": 4.0,
        "cuda_compatible": True,
        "supports_text_to_video": True,
        "requires_download": False,
        "is_cloud": False,
        "format": "three.js/hyperframes",
        "license": "MIT",
    },
    {
        "id": "samuelchristlie/Wan2.1-T2V-1.3B-GGUF:Q4_K_M",
        "name": "Wan 2.1 1.3B GGUF (Q4_K_M, 480p AI Video)",
        "description": "4-bit quantized 480p text-to-video diffusion with CPU offload for 4 GB+ GPUs.",
        "category": "video",
        "engine": "AIVideoEngine",
        "profiles": ("quality",),
        "download_url": "https://huggingface.co/samuelchristlie/Wan2.1-T2V-1.3B-GGUF",
        "file_size_gb": 7.42,
        "installed_size_gb": 7.42,
        "required_vram_gb": 4.0,
        "required_ram_gb": 8.0,
        "cuda_compatible": True,
        "supports_text_to_video": True,
        "requires_download": True,
        "is_cloud": False,
        "format": "gguf",
        "license": "Apache-2.0",
        "quant": "Q4_K_M",
    },
    {
        "id": "samuelchristlie/Wan2.1-T2V-1.3B-GGUF:Q5_K_M",
        "name": "Wan 2.1 1.3B GGUF (Q5_K_M, 480p AI Video)",
        "description": "5-bit quantized 480p text-to-video diffusion for higher motion and detail.",
        "category": "video",
        "engine": "AIVideoEngine",
        "profiles": ("quality",),
        "download_url": "https://huggingface.co/samuelchristlie/Wan2.1-T2V-1.3B-GGUF",
        "file_size_gb": 7.62,
        "installed_size_gb": 7.62,
        "required_vram_gb": 6.0,
        "required_ram_gb": 12.0,
        "cuda_compatible": True,
        "supports_text_to_video": True,
        "requires_download": True,
        "is_cloud": False,
        "format": "gguf",
        "license": "Apache-2.0",
        "quant": "Q5_K_M",
    },
    {
        "id": "hybrid-cloud-ai-studio",
        "name": "Hybrid Cloud AI Studio (Wan 2.2 / LTX-Video / HunyuanVideo)",
        "description": "Cloud GPU-powered multi-model orchestration, lip-sync, and high-res export.",
        "category": "video",
        "engine": "HybridCloudEngine",
        "profiles": ("max",),
        "download_url": "",
        "file_size_gb": 0.0,
        "installed_size_gb": 0.0,
        "required_vram_gb": 0.0,
        "required_ram_gb": 4.0,
        "cuda_compatible": True,
        "supports_text_to_video": True,
        "requires_download": False,
        "is_cloud": True,
        "format": "cloud-gpu",
        "license": "Remote API",
    },
)


def detect_video_hardware() -> dict[str, Any]:
    """Probe real host OS, GPU, CUDA, VRAM, RAM, and disk space without hardcoding."""
    target_os = sys.platform
    target_arch = _platform.machine()
    is_windows_x64 = target_os == "win32" and target_arch.lower() in {"amd64", "x86_64"}

    cuda_available = False
    gpu_model: str | None = None
    try:
        torch = __import__("torch")
        if torch.cuda.is_available():
            cuda_available = True
            gpu_model = torch.cuda.get_device_name(0)
    except Exception:
        pass

    gpus = detect_host_gpus()
    nvidia_gpu = next((g for g in gpus if g.vendor == "nvidia"), None)
    if gpu_model is None and nvidia_gpu is not None:
        gpu_model = nvidia_gpu.name

    mem = memory_budget.available_memory()
    vram_total_gb = mem.get("vram_total_gb")
    if vram_total_gb is None and nvidia_gpu is not None and nvidia_gpu.vram_gb > 0:
        vram_total_gb = nvidia_gpu.vram_gb
    vram_free_gb = mem.get("vram_free_gb")
    ram_total_gb = mem.get("ram_total_gb")
    ram_free_gb = mem.get("ram_available_gb")

    disk_free_gb: float | None = None
    try:
        usage = shutil.disk_usage(hf_cache_dir())
        disk_free_gb = round(usage.free / (1024**3), 2)
    except OSError:
        pass

    if target_os == "win32":
        device_label = "Windows x64" + (" + CUDA" if cuda_available else "")
    elif target_os == "darwin" and target_arch == "arm64":
        device_label = f"Apple Silicon ({target_arch})"
    else:
        device_label = f"{target_os} {target_arch}" + (" + CUDA" if cuda_available else "")

    return {
        "os": target_os,
        "arch": target_arch,
        "is_windows_x64": is_windows_x64,
        "nvidia_gpu": nvidia_gpu is not None or cuda_available,
        "cuda_available": cuda_available,
        "gpu_model": gpu_model,
        "vram_total_gb": vram_total_gb,
        "vram_free_gb": vram_free_gb,
        "ram_total_gb": ram_total_gb,
        "ram_free_gb": ram_free_gb,
        "disk_free_gb": disk_free_gb,
        "device_label": device_label,
    }


def _model_installed(spec: dict[str, Any]) -> tuple[bool, float]:
    """Return (installed, installed_size_gb) from real local cache/files."""
    # Cloud models must never be reported as locally downloaded.
    if spec.get("is_cloud"):
        return False, 0.0
    if not spec.get("requires_download", True):
        return True, 0.0
    entry_id = spec["id"]
    if entry_id == animation_local_model.MODEL_ID:
        installed = animation_local_model.is_model_installed()
    elif spec.get("quant"):
        installed = animation_local_model.is_wan_installed(spec["quant"])
    else:
        installed = False

    cat_entry = next((m for m in KNOWN_MODELS if model_key(m) == entry_id), None)
    size_gb = 0.0
    if cat_entry is not None and shares_repo(cat_entry):
        usage = package_cache_usage(cat_entry)
        if usage:
            size_gb = round(usage["size_on_disk"] / (1024**3), 2)
    if size_gb == 0.0 and installed:
        size_gb = float(spec["installed_size_gb"])
    return installed, size_gb


def _check_compatibility(spec: dict[str, Any], hw: dict[str, Any]) -> tuple[bool, str | None]:
    """Evaluate hardware compatibility honestly against VRAM, RAM, and CUDA."""
    from services.video_engines import cloud_video_configured

    if spec.get("is_cloud"):
        if not cloud_video_configured():
            return False, "Configure ANIMESTUDIO_CLOUD_VIDEO_URL for remote GPU rendering."
        return True, None

    req_vram = float(spec["required_vram_gb"])
    req_ram = float(spec["required_ram_gb"])

    if spec.get("requires_download", True) and not hw.get("cuda_available"):
        # Local AI video diffusion requires CUDA for practical 480p generation.
        return False, "Requires a CUDA-capable NVIDIA GPU."

    vram_total = hw.get("vram_total_gb")
    if vram_total is not None and vram_total + 0.25 < req_vram:
        return (
            False,
            f"Requires {req_vram:.1f} GB VRAM ({vram_total:.1f} GB detected).",
        )

    ram_total = hw.get("ram_total_gb")
    if ram_total is not None and ram_total + 0.25 < req_ram:
        return (
            False,
            f"Requires {req_ram:.1f} GB system RAM ({ram_total:.1f} GB detected).",
        )

    return True, None


def get_video_pack_state(tier: str | None = None) -> dict[str, Any]:
    """Build the full Video Model Pack state for Settings -> Models."""
    hw = detect_video_hardware()
    active_pref = get_active_video_pack()
    selected_tier = tier if tier in TIERS else (active_pref.get("tier") if active_pref else "balanced")
    if selected_tier not in TIERS:
        selected_tier = "balanced"

    models_out: list[dict[str, Any]] = []
    for spec in _VIDEO_PACK_SPECS:
        installed, installed_size_gb = _model_installed(spec)
        compatible, compat_reason = _check_compatibility(spec, hw)
        models_out.append({
            **{k: v for k, v in spec.items() if k != "profiles"},
            "profiles": list(spec["profiles"]),
            "installed": installed,
            "installed_size_gb": installed_size_gb,
            "installation_status": "installed" if installed else "not_installed",
            "compatible": compatible,
            "compatibility_reason": compat_reason,
        })

    pack_models = [m for m in models_out if selected_tier in m["profiles"]]
    compatible_models = [m for m in pack_models if m["compatible"]]
    installed_models = [m for m in pack_models if m["installed"]]
    missing_compatible = [
        m for m in compatible_models if not m["installed"] and m.get("requires_download", True)
    ]

    total_download_gb = round(sum(float(m["file_size_gb"]) for m in missing_compatible), 2)
    total_installed_gb = round(sum(float(m["installed_size_gb"]) for m in installed_models), 2)

    return {
        "hardware": hw,
        "tier": selected_tier,
        "tiers": list(TIERS),
        "active": active_pref,
        "models": pack_models,
        "all_models": models_out,
        "summary": {
            "selected_count": len(pack_models),
            "compatible_count": len(compatible_models),
            "installed_count": len(installed_models),
            "total_installed_gb": total_installed_gb,
            "total_download_gb": total_download_gb,
            "available_disk_gb": hw["disk_free_gb"],
        },
    }


def get_active_video_pack() -> dict[str, Any] | None:
    value = prefs.get(VIDEO_PACK_PREF_KEY, None)
    return value if isinstance(value, dict) else None


def activate_video_pack(tier: str, model_ids: list[str] | None = None) -> dict[str, Any]:
    """Activate compatible models for ``tier`` without altering other model families."""
    if tier not in TIERS:
        raise ValueError(f"Unknown video pack profile: {tier!r}")
    state = get_video_pack_state(tier)
    compatible_ids = [m["id"] for m in state["models"] if m["compatible"]]
    if model_ids is not None:
        allowed = set(compatible_ids)
        chosen = [mid for mid in model_ids if mid in allowed]
    else:
        chosen = compatible_ids
    if not chosen:
        raise ValueError("No compatible video models are available for this profile on your hardware.")

    active_quant = next(
        (m.get("quant") for m in state["models"] if m["id"] in chosen and m.get("quant")),
        None,
    )
    payload = {
        "tier": tier,
        "models": chosen,
        "quant": active_quant,
    }
    prefs.set_(VIDEO_PACK_PREF_KEY, payload)
    return payload

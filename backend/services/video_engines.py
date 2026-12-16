"""Four-level video generation engines with a shared interface.

1. ProgrammaticAnimationEngine (FAST)  - HTML/CSS/SVG/JS + GSAP (no diffusion models)
2. MotionGraphicsEngine (BALANCED)     - GSAP + Three.js + HyperFrames
3. AIVideoEngine (QUALITY)             - Local GGUF/diffusers (Wan 2.1/2.2, LTX, Hunyuan) or cloud
4. HybridCloudEngine (MAX)             - Remote GPU orchestration + FFmpeg audio/subtitles
"""
from __future__ import annotations

import abc
import asyncio
import json
import os
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, AsyncIterator

from core.config import DATA_DIR
from services import animation_local_model, animation_renderer
from services.animation_styles import editable_defaults, resolve_style


def cloud_video_config() -> dict[str, str | None]:
    """Return configured remote GPU worker / cloud video API settings."""
    url = os.environ.get("ANIMESTUDIO_CLOUD_VIDEO_URL", "").strip() or None
    api_key = os.environ.get("ANIMESTUDIO_CLOUD_API_KEY", "").strip() or None
    return {"url": url, "api_key": api_key}


def cloud_video_configured() -> bool:
    cfg = cloud_video_config()
    return bool(cfg["url"])


@dataclass
class VideoGenerationContext:
    job_id: str
    style_id: str
    prompt: str
    task_manager: Any
    target_duration: float | None = None
    quant: str | None = None
    model_id: str | None = None
    audio_path: str | None = None
    subtitle_path: str | None = None
    prefer_cloud: bool = False
    title: str | None = None
    negative_prompt: str | None = None
    aspect_ratio: str | None = None
    resolution: str | None = None
    fps: int | None = None
    voiceover_language: str | None = None
    captions: bool | None = None
    reference_image: str | None = None


def resolve_dimensions(aspect_ratio: str | None, resolution: str | None) -> tuple[int, int]:
    """Map aspect ratio + resolution label to even-aligned (width, height)."""
    res = (resolution or "480p").lower()
    ar = aspect_ratio or "16:9"
    base_h = 1080 if res == "1080p" else 720 if res == "720p" else 480
    if ar == "9:16":
        w = base_h
        h = round(base_h * 16 / 9)
    elif ar == "1:1":
        w = base_h
        h = base_h
    else:
        w = round(base_h * 16 / 9)
        h = base_h
    # Ensure dimensions are multiples of 16 for video diffusion/H.264.
    return max(256, (w // 16) * 16), max(256, (h // 16) * 16)


def _sse(payload: dict[str, Any]) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


class VideoEngine(abc.ABC):
    """Shared interface for all four video generation tiers."""

    tier: str
    name: str
    requires_local_model: bool = False
    is_cloud: bool = False

    @abc.abstractmethod
    def validate(self, ctx: VideoGenerationContext | None = None) -> tuple[bool, str | None]:
        """Validate prerequisites (runtime, local weights, or cloud config)."""

    @abc.abstractmethod
    def generate(self, ctx: VideoGenerationContext) -> AsyncIterator[str]:
        """Yield SSE progress/done/error events for a video generation job."""


class ProgrammaticAnimationEngine(VideoEngine):
    """FAST tier: Claude Animation Skills HTML/CSS/SVG/JS + GSAP, no AI downloads."""

    tier = "fast"
    name = "Programmatic Animation Engine"
    requires_local_model = False
    is_cloud = False

    def validate(self, ctx: VideoGenerationContext | None = None) -> tuple[bool, str | None]:
        try:
            animation_renderer.renderer_environment()
        except animation_renderer.RendererUnavailable as exc:
            return False, str(exc)
        return True, None

    async def generate(self, ctx: VideoGenerationContext) -> AsyncIterator[str]:
        from services.animation_generation import generate_animation

        ok, reason = self.validate(ctx)
        if not ok:
            raise RuntimeError(reason or "Programmatic renderer unavailable.")

        style = resolve_style(ctx.style_id)
        if animation_local_model.is_model_installed():
            async for ev in generate_animation(
                ctx.job_id,
                style.id,
                ctx.prompt,
                animation_local_model.PROVIDER_ID,
                ctx.task_manager,
                target_duration=ctx.target_duration,
            ):
                yield ev
            return

        # Zero-download fast path: populate template fields deterministically from prompt.
        fields = editable_defaults(style.id)
        if "title" in fields and isinstance(fields["title"], str):
            fields["title"] = ctx.prompt.strip()[:60]
        if "subtitle" in fields and isinstance(fields["subtitle"], str):
            fields["subtitle"] = style.name
        if "destination" in fields and isinstance(fields["destination"], str):
            fields["destination"] = ctx.prompt.strip()[:25] or "Scene"

        async for ev in generate_animation(
            ctx.job_id,
            style.id,
            None,
            None,
            ctx.task_manager,
            sample_fields=fields,
            target_duration=ctx.target_duration,
        ):
            yield ev


class MotionGraphicsEngine(VideoEngine):
    """BALANCED tier: GSAP + Three.js + HyperFrames browser-based motion graphics."""

    tier = "balanced"
    name = "Motion Graphics Engine"
    requires_local_model = False
    is_cloud = False

    def validate(self, ctx: VideoGenerationContext | None = None) -> tuple[bool, str | None]:
        try:
            animation_renderer.renderer_environment()
        except animation_renderer.RendererUnavailable as exc:
            return False, str(exc)
        return True, None

    async def generate(self, ctx: VideoGenerationContext) -> AsyncIterator[str]:
        from services.animation_generation import generate_animation

        ok, reason = self.validate(ctx)
        if not ok:
            raise RuntimeError(reason or "Motion graphics renderer unavailable.")

        style = resolve_style(ctx.style_id)
        if animation_local_model.is_model_installed():
            async for ev in generate_animation(
                ctx.job_id,
                style.id,
                ctx.prompt,
                animation_local_model.PROVIDER_ID,
                ctx.task_manager,
                target_duration=ctx.target_duration,
            ):
                yield ev
            return

        fields = editable_defaults(style.id)
        if "title" in fields and isinstance(fields["title"], str):
            fields["title"] = ctx.prompt.strip()[:60]
        async for ev in generate_animation(
            ctx.job_id,
            style.id,
            None,
            None,
            ctx.task_manager,
            sample_fields=fields,
            target_duration=ctx.target_duration,
        ):
            yield ev


class AIVideoEngine(VideoEngine):
    """QUALITY tier: Local open-weight AI video (Wan 2.1/2.2, LTX-Video, HunyuanVideo) or cloud."""

    tier = "quality"
    name = "AI Video Engine"
    requires_local_model = True
    is_cloud = False

    def validate(self, ctx: VideoGenerationContext | None = None) -> tuple[bool, str | None]:
        if ctx and ctx.prefer_cloud:
            if not cloud_video_configured():
                return False, "Cloud AI video API is not configured (set ANIMESTUDIO_CLOUD_VIDEO_URL)."
            return True, None

        quant = (ctx.quant if ctx else None) or animation_local_model.DEFAULT_WAN_QUANT
        ok, reason, _bundle = animation_local_model.validate_wan_model(quant)
        if ok:
            try:
                animation_renderer.wan_renderer_environment()
            except animation_renderer.RendererUnavailable as exc:
                return False, str(exc)
            return True, None
        if cloud_video_configured():
            return True, None
        return False, reason

    async def generate(self, ctx: VideoGenerationContext) -> AsyncIterator[str]:
        from services.animation_generation import _generate_wan_animation

        if ctx.prefer_cloud or (
            not animation_local_model.is_wan_installed(ctx.quant) and cloud_video_configured()
        ):
            cloud = HybridCloudEngine()
            async for ev in cloud.generate(ctx):
                yield ev
            return

        width, height = resolve_dimensions(ctx.aspect_ratio, ctx.resolution)
        fps = ctx.fps or 16
        async for ev in _generate_wan_animation(
            ctx.job_id,
            ctx.style_id,
            ctx.prompt,
            ctx.task_manager,
            quant=ctx.quant,
            target_duration=ctx.target_duration,
            audio_path=ctx.audio_path,
            subtitle_path=ctx.subtitle_path,
        ):
            yield ev


class HybridCloudEngine(VideoEngine):
    """MAX tier: Cloud GPU-powered orchestration with local FFmpeg preview/compositing."""

    tier = "max"
    name = "Hybrid Cloud AI Studio"
    requires_local_model = False
    is_cloud = True

    def validate(self, ctx: VideoGenerationContext | None = None) -> tuple[bool, str | None]:
        cfg = cloud_video_config()
        if not cfg["url"]:
            return (
                False,
                "Cloud GPU worker is not configured. Set ANIMESTUDIO_CLOUD_VIDEO_URL (and optional ANIMESTUDIO_CLOUD_API_KEY).",
            )
        return True, None

    def _orchestrate_model(self, prompt: str) -> str:
        lower = prompt.lower()
        if any(w in lower for w in ("character", "story", "dialogue", "scene")):
            return "hunyuan-video"
        if any(w in lower for w in ("fast", "kinetic", "motion")):
            return "ltx-video"
        return "wan-2.2"

    def _submit_remote(self, ctx: VideoGenerationContext, out_path: Path) -> Path:
        cfg = cloud_video_config()
        url = str(cfg["url"]).rstrip("/") + "/generate"
        model_choice = ctx.model_id or self._orchestrate_model(ctx.prompt)
        body = json.dumps({
            "prompt": ctx.prompt,
            "style_id": ctx.style_id,
            "model": model_choice,
            "target_duration": ctx.target_duration,
        }).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if cfg["api_key"]:
            headers["Authorization"] = f"Bearer {cfg['api_key']}"
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=120) as resp:  # nosec B310 -- explicit user-configured cloud URL
            data = resp.read()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(data)
        return out_path

    async def generate(self, ctx: VideoGenerationContext) -> AsyncIterator[str]:
        ok, reason = self.validate(ctx)
        if not ok:
            raise RuntimeError(reason or "Cloud video API is not configured.")

        yield _sse({
            "type": "progress",
            "stage": "planning",
            "percent": 15,
            "detail": f"Orchestrating cloud render ({self._orchestrate_model(ctx.prompt)})",
        })
        job_dir = Path(DATA_DIR) / "animations" / ctx.job_id
        raw_path = job_dir / "cloud_raw.mp4"
        video_path = job_dir / "output.mp4"

        yield _sse({
            "type": "progress",
            "stage": "rendering",
            "percent": 50,
            "detail": "Rendering on remote GPU worker",
        })
        await asyncio.to_thread(self._submit_remote, ctx, raw_path)

        ffmpeg_bin = animation_renderer.wan_renderer_environment()
        await asyncio.to_thread(
            animation_renderer.composite_wan_video,
            ffmpeg_bin,
            raw_path,
            video_path,
            target_duration=ctx.target_duration,
            audio_path=Path(ctx.audio_path) if ctx.audio_path else None,
            subtitle_path=Path(ctx.subtitle_path) if ctx.subtitle_path else None,
        )
        yield _sse({
            "type": "done",
            "style_id": ctx.style_id,
            "model_id": self._orchestrate_model(ctx.prompt),
            "duration": round(ctx.target_duration or 5.0, 2),
            "storyboard": [],
            "video_url": f"/animation/jobs/{ctx.job_id}/video",
        })


_ENGINES: dict[str, VideoEngine] = {
    "fast": ProgrammaticAnimationEngine(),
    "balanced": MotionGraphicsEngine(),
    "quality": AIVideoEngine(),
    "max": HybridCloudEngine(),
}


def get_video_engine(tier: str) -> VideoEngine:
    engine = _ENGINES.get(tier)
    if engine is None:
        raise ValueError(f"Unknown video engine tier: {tier!r}")
    return engine


def recommend_video_tier(hw: dict[str, Any]) -> str:
    """Hardware-aware tier selection across low-end and high-end systems."""
    if cloud_video_configured():
        return "max"
    cuda = bool(hw.get("cuda_available"))
    vram = hw.get("vram_total_gb") or 0.0
    ram = hw.get("ram_total_gb") or 0.0
    if cuda and vram >= 4.0 and ram >= 8.0 and animation_local_model.is_wan_installed():
        return "quality"
    if ram >= 8.0:
        return "balanced"
    return "fast"

"""Local, template-backed AI animation generation endpoints."""
from __future__ import annotations

import json
import re
import shutil
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from api.dependencies import consumer_generation, require_consumer_reads_admin_writes
from core import job_store
from core.config import DATA_DIR
from core.tasks import task_manager
from schemas.requests import AnimationGenerateRequest
from services.animation_generation import generate_animation
from services import animation_local_model
from services.animation_renderer import (
    RendererUnavailable,
    renderer_environment,
    renderer_status,
    wan_renderer_environment,
    wan_renderer_status,
)
from services.animation_styles import editable_defaults, list_styles, resolve_style

router = APIRouter(dependencies=[Depends(require_consumer_reads_admin_writes)])
_JOB_ID = re.compile(r"^animation_[0-9a-f]{32}$")


def _job_output_path(job_id: str) -> Path:
    if not _JOB_ID.fullmatch(job_id):
        raise HTTPException(status_code=404, detail="Animation job not found.")
    return Path(DATA_DIR) / "animations" / job_id / "output.mp4"


def _public_job(job: dict[str, Any]) -> dict[str, Any]:
    try:
        meta = json.loads(job.get("meta_json") or "{}")
    except (TypeError, ValueError):
        meta = {}
    if not isinstance(meta, dict):
        meta = {}

    storyboard = None
    done = None
    for row in job_store.events_since(job["id"]):
        try:
            event = json.loads(row["payload"])
        except (TypeError, ValueError):
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") == "storyboard":
            storyboard = event.get("storyboard")
        elif event.get("type") == "done":
            done = event

    result = {
        "id": job["id"],
        "status": job["status"],
        "created_at": job.get("created_at"),
        "updated_at": job.get("updated_at"),
        "style_id": meta.get("style_id"),
        "prompt": meta.get("prompt"),
        "title": meta.get("title"),
        "tier": meta.get("tier"),
        "model_id": meta.get("model_id"),
        "resolution": meta.get("resolution"),
        "aspect_ratio": meta.get("aspect_ratio"),
        "fps": meta.get("fps"),
        "preview": meta.get("preview") is True,
        "storyboard": storyboard,
        "error": job.get("error"),
        "video_url": None,
        "duration": None,
    }
    if done and job["status"] == "done":
        video_path = _job_output_path(job["id"])
        if video_path.is_file() and video_path.stat().st_size:
            result["video_url"] = f"/animation/jobs/{job['id']}/video"
            result["duration"] = done.get("duration")
            result["storyboard"] = done.get("storyboard", storyboard)
    return result


@router.get("/animation/styles")
def get_animation_styles() -> dict[str, Any]:
    return {"styles": list_styles()}


@router.get("/animation/status")
def get_animation_status() -> dict[str, Any]:
    from services.video_model_packs import get_active_video_pack

    ready = animation_local_model.is_model_installed()
    template_provider = {
        "id": animation_local_model.PROVIDER_ID,
        "name": animation_local_model.DISPLAY_NAME,
        "local": True,
        "ready": ready,
        "reason": None if ready else "Download the local animation planner model from Settings > Models > Script & Scene.",
    }
    active_pack = get_active_video_pack()
    preferred_quant = active_pack.get("quant") if isinstance(active_pack, dict) else None
    wan_info = (
        animation_local_model.wan_status(quant=preferred_quant)
        if preferred_quant
        else animation_local_model.wan_status()
    )
    return {
        "renderer": renderer_status(),
        "wan_renderer": wan_renderer_status(),
        "provider": template_provider,
        "providers": [template_provider, wan_info],
        "active_video_pack": active_pack,
    }


@router.post("/animation/styles/{style_id}/preview")
@consumer_generation
async def start_animation_style_preview(style_id: str) -> dict[str, str]:
    try:
        style = resolve_style(style_id)
        if not style.supported:
            raise ValueError("This animation style is not available for generation yet.")
        renderer_environment()
        fields = editable_defaults(style.id)
        if style.id == "map-route":
            fields.update(destination="Old Town to Coast", minutes=18, distance=4.2)
        elif style.id == "graph":
            fields.update(
                label="Monthly growth",
                values=[12, 26, 38, 61, 83],
                labels=["Jan", "Feb", "Mar", "Apr", "May"],
            )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RendererUnavailable as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc

    job_id = f"animation_{uuid.uuid4().hex}"
    await task_manager.add_task(
        job_id,
        "animation_preview",
        generate_animation,
        job_id,
        style.id,
        None,
        None,
        task_manager,
        sample_fields=fields,
        meta={"style_id": style.id, "preview": True},
    )
    return {"task_id": job_id}


@router.post("/animation/generate")
@consumer_generation
async def start_animation_generation(req: AnimationGenerateRequest) -> dict[str, str]:
    prompt = req.prompt.strip()
    if not prompt:
        raise HTTPException(status_code=422, detail="Enter a story prompt.")
    if req.tier:
        from services.video_engines import VideoGenerationContext, get_video_engine

        try:
            style = resolve_style(req.style_id)
            if not style.supported:
                raise ValueError("This animation style is not available for generation yet.")
            engine = get_video_engine(req.tier)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        job_id = f"animation_{uuid.uuid4().hex}"
        ctx = VideoGenerationContext(
            job_id=job_id,
            style_id=style.id,
            prompt=prompt,
            task_manager=task_manager,
            target_duration=req.target_duration,
            quant=req.quant,
            model_id=req.model_id,
            title=req.title,
            negative_prompt=req.negative_prompt,
            aspect_ratio=req.aspect_ratio,
            resolution=req.resolution,
            fps=req.fps,
            voiceover_language=req.voiceover_language,
            captions=req.captions,
            reference_image=req.reference_image,
        )
        ok, reason = engine.validate(ctx)
        if not ok:
            raise HTTPException(status_code=409, detail=reason or "Video engine validation failed.")
        await task_manager.add_task(
            job_id,
            "animation_generate",
            engine.generate,
            ctx,
            meta={
                "style_id": style.id,
                "prompt": prompt,
                "tier": req.tier,
                "title": req.title,
                "model_id": req.model_id or engine.name,
                "resolution": req.resolution or "480p",
                "aspect_ratio": req.aspect_ratio or "16:9",
                "fps": req.fps or 16,
            },
        )
        return {"task_id": job_id}

    use_wan = (
        req.model_id == animation_local_model.WAN_PROVIDER_ID
        or req.confirmed_provider_id == animation_local_model.WAN_PROVIDER_ID
    )
    try:
        style = resolve_style(req.style_id)
        if not style.supported:
            raise ValueError("This animation style is not available for generation yet.")
        if use_wan:
            wan_renderer_environment()
        else:
            renderer_environment()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RendererUnavailable as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc

    if use_wan:
        if req.confirmed_provider_id != animation_local_model.WAN_PROVIDER_ID:
            raise HTTPException(
                status_code=409,
                detail="The local animation backend changed. Review it before generating.",
            )
        active_quant = req.quant or animation_local_model.DEFAULT_WAN_QUANT
        if active_quant not in animation_local_model.WAN_QUANT_SPECS:
            raise HTTPException(status_code=422, detail=f"Unsupported Wan 2.1 quantization: {active_quant}")
        if not animation_local_model.is_wan_installed(active_quant):
            _ok, reason, _bundle = animation_local_model.validate_wan_model(active_quant)
            raise HTTPException(
                status_code=409,
                detail=reason or f"Wan 2.1 ({active_quant}) local weights are not installed.",
            )
        job_id = f"animation_{uuid.uuid4().hex}"
        await task_manager.add_task(
            job_id,
            "animation_generate",
            generate_animation,
            job_id,
            style.id,
            prompt,
            animation_local_model.WAN_PROVIDER_ID,
            task_manager,
            target_duration=req.target_duration,
            model_id=animation_local_model.WAN_PROVIDER_ID,
            quant=active_quant,
            meta={
                "style_id": style.id,
                "prompt": prompt,
                "model_id": animation_local_model.WAN_PROVIDER_ID,
                "quant": active_quant,
            },
        )
        return {"task_id": job_id}

    if not animation_local_model.is_model_installed():
        raise HTTPException(
            status_code=409,
            detail="Download the local animation planner model from Settings > Models > LLM.",
        )
    if animation_local_model.PROVIDER_ID != req.confirmed_provider_id:
        raise HTTPException(
            status_code=409,
            detail="The local animation planner changed. Review it before generating.",
        )

    job_id = f"animation_{uuid.uuid4().hex}"
    await task_manager.add_task(
        job_id,
        "animation_generate",
        generate_animation,
        job_id,
        style.id,
        prompt,
        animation_local_model.PROVIDER_ID,
        task_manager,
        target_duration=req.target_duration,
        meta={"style_id": style.id, "prompt": prompt},
    )
    return {"task_id": job_id}


@router.post("/animation/wan/unload")
def unload_wan_model() -> dict[str, bool]:
    return {"unloaded": animation_local_model.unload_wan_pipeline()}


@router.get("/animation/jobs")
def list_animation_jobs(limit: int = 50) -> dict[str, list[dict[str, Any]]]:
    jobs = job_store.list_jobs(types=("animation_generate",), limit=max(1, min(200, limit)))
    return {"jobs": [_public_job(job) for job in jobs]}


@router.get("/animation/jobs/{job_id}")
def get_animation_job(job_id: str) -> dict[str, Any]:
    if not _JOB_ID.fullmatch(job_id):
        raise HTTPException(status_code=404, detail="Animation job not found.")
    job = job_store.get(job_id)
    if job is None or job.get("type") not in {"animation_generate", "animation_preview"}:
        raise HTTPException(status_code=404, detail="Animation job not found.")
    return _public_job(job)


@router.post("/animation/jobs/{job_id}/cancel")
def cancel_animation_job(job_id: str) -> dict[str, bool]:
    if not _JOB_ID.fullmatch(job_id):
        raise HTTPException(status_code=404, detail="Animation job not found.")
    job = job_store.get(job_id)
    if job is None or job.get("type") not in {"animation_generate", "animation_preview"}:
        raise HTTPException(status_code=404, detail="Animation job not found.")
    if not task_manager.cancel_task(job_id):
        raise HTTPException(status_code=409, detail="This animation job is no longer running.")
    return {"cancelled": True}


@router.get("/animation/jobs/{job_id}/video")
def get_animation_video(job_id: str) -> FileResponse:
    if not _JOB_ID.fullmatch(job_id):
        raise HTTPException(status_code=404, detail="Animation video not found.")
    job = job_store.get(job_id)
    if job is None or job.get("type") not in {"animation_generate", "animation_preview"} or job.get("status") != "done":
        raise HTTPException(status_code=404, detail="Animation video not found.")
    video_path = _job_output_path(job_id)
    if not video_path.is_file() or not video_path.stat().st_size:
        raise HTTPException(status_code=404, detail="Animation video not found.")
    return FileResponse(video_path, media_type="video/mp4")


@router.delete("/animation/jobs/{job_id}")
def delete_animation_job(job_id: str) -> dict[str, bool]:
    if not _JOB_ID.fullmatch(job_id):
        raise HTTPException(status_code=404, detail="Animation job not found.")
    task_manager.cancel_task(job_id)
    job_dir = Path(DATA_DIR) / "animations" / job_id
    shutil.rmtree(job_dir, ignore_errors=True)
    job_store.delete(job_id)
    return {"deleted": True}

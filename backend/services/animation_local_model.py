"""In-process local language model used to plan template-backed animations."""
from __future__ import annotations

import gc
import os
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from core.config import DATA_DIR
from services import local_model_paths, memory_budget
from services.hf_revisions import revision_for
from services.model_catalogue import (
    KNOWN_MODELS,
    WAN_2_1_MODEL_ID,
    WAN_2_1_QUANTS,
    _snapshot_dirs,
    model_key,
    snapshot_is_complete,
)

MODEL_ID = "Qwen/Qwen2.5-1.5B-Instruct"
PROVIDER_ID = "animestudio-local"
DISPLAY_NAME = "AnimeStudio Local (Qwen2.5 1.5B)"
SCRIPT_SCENE_ENGINE_ID = "qwen2.5-1.5b-instruct"
_MODEL_SPEC = next((model for model in KNOWN_MODELS if model_key(model) == MODEL_ID), None)
_MODEL_LOCK = threading.Lock()
_LOADED: tuple[Any, Any, str] | None = None


def model_snapshot() -> Path | None:
    """Return the configured local Script & Scene folder or pinned HF snapshot."""
    configured = os.environ.get("ANIMESTUDIO_SCRIPT_SCENE_MODEL", "").strip() or local_model_paths.get(
        "script_scene", SCRIPT_SCENE_ENGINE_ID
    )
    if configured:
        try:
            validated = local_model_paths.validate("script_scene", SCRIPT_SCENE_ENGINE_ID, configured)
            return Path(validated)
        except local_model_paths.LocalModelError:
            pass
    if _MODEL_SPEC is None:
        raise RuntimeError(f"Animation planner model {MODEL_ID!r} is missing from the catalogue.")
    revision = revision_for(MODEL_ID)
    for snapshot in _snapshot_dirs(MODEL_ID):
        path = Path(snapshot)
        if path.name == revision and snapshot_is_complete(_MODEL_SPEC, str(path)):
            return path
    return None


def is_model_installed() -> bool:
    return model_snapshot() is not None


def _load_runtime() -> tuple[Any, Any, str]:
    global _LOADED
    if _LOADED is not None:
        return _LOADED
    with _MODEL_LOCK:
        if _LOADED is not None:
            return _LOADED
        snapshot = model_snapshot()
        if snapshot is None:
            raise RuntimeError(
                "Download the local animation planner model from Settings > Models > LLM."
            )

        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        if torch.cuda.is_available():
            device = "cuda"
            dtype = torch.float16
        elif torch.backends.mps.is_available():
            device = "mps"
            dtype = torch.float16
        else:
            device = "cpu"
            dtype = torch.float32

        tokenizer = AutoTokenizer.from_pretrained(
            snapshot,
            local_files_only=True,
            trust_remote_code=False,
        )
        model = AutoModelForCausalLM.from_pretrained(
            snapshot,
            dtype=dtype,
            local_files_only=True,
            trust_remote_code=False,
            use_safetensors=True,
            low_cpu_mem_usage=True,
        )
        model.to(device)
        model.eval()
        _LOADED = (tokenizer, model, device)
        return _LOADED


def generate_completion(
    *,
    system: str,
    user: str,
    temperature: float | None = None,
) -> str:
    """Generate a completion using only the explicitly installed local snapshot."""
    tokenizer, model, device = _load_runtime()
    inputs = tokenizer.apply_chat_template(
        [{"role": "system", "content": system}, {"role": "user", "content": user}],
        tokenize=True,
        add_generation_prompt=True,
        return_tensors="pt",
        return_dict=True,
    )
    inputs = {name: tensor.to(device) for name, tensor in inputs.items()}
    options: dict[str, Any] = {
        "max_new_tokens": 768,
        "do_sample": temperature is not None and temperature > 0,
        "pad_token_id": tokenizer.pad_token_id or tokenizer.eos_token_id,
        "eos_token_id": tokenizer.eos_token_id,
    }
    if temperature is not None and temperature > 0:
        options["temperature"] = temperature
    import torch

    with torch.inference_mode():
        generated = model.generate(**inputs, **options)
    input_length = inputs["input_ids"].shape[-1]
    return tokenizer.decode(generated[0, input_length:], skip_special_tokens=True).strip()


def plan_scene_script(style_id: str, prompt: str) -> dict[str, Any] | None:
    """Use the local Script & Scene model when installed to enrich scene prompts and lines."""
    if not is_model_installed():
        return None
    import json

    raw = generate_completion(
        system=(
            "You are a concise Script & Scene planner for a local animation studio. "
            'Return only one JSON object: {"visual_prompt": string, "narration": string, '
            '"captions": [string, ...]}.'
        ),
        user=f"Style: {style_id}\nPrompt: {prompt.strip()}",
        temperature=0.2,
    )
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict) and isinstance(parsed.get("visual_prompt"), str):
            return {
                "visual_prompt": parsed["visual_prompt"].strip() or prompt.strip(),
                "narration": str(parsed.get("narration") or "").strip(),
                "captions": [str(c).strip() for c in (parsed.get("captions") or []) if str(c).strip()],
            }
    except (TypeError, ValueError):
        pass
    return {"visual_prompt": prompt.strip(), "narration": "", "captions": []}


# ── Wan 2.1 (1.3B) GGUF local video-diffusion backend ──────────────────────

WAN_PROVIDER_ID = WAN_2_1_MODEL_ID
WAN_DISPLAY_NAME = "Wan 2.1 (1.3B GGUF)"
WAN_QUANTS = WAN_2_1_QUANTS
DEFAULT_WAN_QUANT = "Q4_K_M"
WAN_REPO_ID = "samuelchristlie/Wan2.1-T2V-1.3B-GGUF"
WAN_ARTIFACTS_REPO_ID = "Comfy-Org/Wan_2.1_ComfyUI_repackaged"
WAN_TEXT_ENCODER_FILE = "umt5_xxl_fp8_e4m3fn_scaled.safetensors"
WAN_VAE_FILE = "wan_2.1_vae.safetensors"

WAN_QUANT_SPECS: dict[str, dict[str, Any]] = {
    "Q4_K_M": {
        "file": "Wan2.1-T2V-1.3B-Q4_K_M.gguf",
        "size_gb": 4.8,
        "vram_gb": 6.0,
        "ram_gb": 12.0,
    },
    "Q5_K_M": {
        "file": "Wan2.1-T2V-1.3B-Q5_K_M.gguf",
        "size_gb": 5.0,
        "vram_gb": 6.5,
        "ram_gb": 12.0,
    },
}

_WAN_LOCK = threading.Lock()
_WAN_LOADED: dict[str, Any] | None = None


@dataclass(frozen=True)
class WanModelBundle:
    quant: str
    model_path: Path
    text_encoder_path: Path | None
    vae_path: Path | None
    root_dir: Path
    source: str  # "local_dir" | "hf_cache"


def wan_models_dir() -> Path:
    """Return the configured local directory for Wan 2.1 GGUF weights."""
    env_dir = os.environ.get("ANIMESTUDIO_WAN_MODEL", "").strip()
    if env_dir:
        return Path(env_dir)
    configured = local_model_paths.get("animation", WAN_PROVIDER_ID)
    if configured:
        return Path(configured)
    return Path(DATA_DIR) / "models" / WAN_PROVIDER_ID


def _find_file_under(root: Path, filename: str) -> Path | None:
    if not root.is_dir():
        return None
    direct = root / filename
    if direct.is_file():
        return direct
    for candidate in root.rglob(filename):
        if candidate.is_file():
            return candidate
    return None


def _discover_artifacts(local_root: Path) -> tuple[Path | None, Path | None]:
    text_encoder = _find_file_under(local_root, WAN_TEXT_ENCODER_FILE)
    vae = _find_file_under(local_root, WAN_VAE_FILE)
    if text_encoder is None or vae is None:
        for snap in _snapshot_dirs(WAN_ARTIFACTS_REPO_ID):
            snap_path = Path(snap)
            if text_encoder is None:
                text_encoder = _find_file_under(snap_path, WAN_TEXT_ENCODER_FILE)
            if vae is None:
                vae = _find_file_under(snap_path, WAN_VAE_FILE)
    return text_encoder, vae


def discover_wan_model(quant: str | None = None) -> WanModelBundle | None:
    """Discover a local Wan 2.1 GGUF bundle without contacting the network."""
    target_quants = (quant,) if quant else WAN_QUANTS
    local_root = wan_models_dir()
    for q in target_quants:
        spec = WAN_QUANT_SPECS.get(q)
        if spec is None:
            continue
        model_file = _find_file_under(local_root, spec["file"])
        if model_file is not None:
            te_path, vae_path = _discover_artifacts(local_root)
            return WanModelBundle(
                quant=q,
                model_path=model_file,
                text_encoder_path=te_path,
                vae_path=vae_path,
                root_dir=local_root,
                source="local_dir",
            )
    for q in target_quants:
        spec = WAN_QUANT_SPECS.get(q)
        if spec is None:
            continue
        for snap in _snapshot_dirs(WAN_REPO_ID):
            snap_path = Path(snap)
            model_file = _find_file_under(snap_path, spec["file"])
            if model_file is not None:
                te_path, vae_path = _discover_artifacts(snap_path)
                return WanModelBundle(
                    quant=q,
                    model_path=model_file,
                    text_encoder_path=te_path,
                    vae_path=vae_path,
                    root_dir=snap_path,
                    source="hf_cache",
                )
    return None


def _verify_safetensors_header(path: Path, label: str) -> tuple[bool, str | None]:
    """Verify a .safetensors file has a valid, non-truncated header."""
    try:
        size = path.stat().st_size
        if size < 8:
            return False, f"Corrupted or truncated {label} ({path.name})"
        with path.open("rb") as fh:
            header_len = int.from_bytes(fh.read(8), "little")
        if header_len <= 0 or header_len > size - 8:
            return False, f"Corrupted or incomplete {label} ({path.name})"
    except OSError as exc:
        return False, f"Could not read {label} ({path.name}): {exc}"
    return True, None


def _has_wan_tokenizer(bundle: WanModelBundle) -> bool:
    for candidate in (bundle.root_dir, bundle.root_dir / "tokenizer"):
        if (candidate / "tokenizer_config.json").is_file() or (candidate / "spiece.model").is_file():
            return True
    for snap in _snapshot_dirs("Wan-AI/Wan2.1-T2V-1.3B-Diffusers"):
        tok = Path(snap) / "tokenizer"
        if (tok / "tokenizer_config.json").is_file() or (tok / "spiece.model").is_file():
            return True
    return False


def verify_wan_bundle(bundle: WanModelBundle) -> tuple[bool, str | None]:
    """Verify GGUF magic header, safetensors headers, tokenizer, and cache completeness."""
    if not bundle.model_path.is_file() or bundle.model_path.stat().st_size <= 0:
        return False, f"Missing or empty GGUF weights: {bundle.model_path.name}"
    if bundle.model_path.name.endswith(".incomplete"):
        return False, f"Wan 2.1 download is incomplete: {bundle.model_path.name}"
    if bundle.source == "hf_cache":
        from services.model_catalogue import _install_pending

        if _install_pending(str(bundle.root_dir)):
            return False, "Wan 2.1 download is still in progress or incomplete."
    try:
        with bundle.model_path.open("rb") as fh:
            magic = fh.read(4)
        if magic != b"GGUF":
            return False, f"Invalid GGUF header in {bundle.model_path.name}"
    except OSError as exc:
        return False, f"Could not read {bundle.model_path.name}: {exc}"
    if bundle.text_encoder_path is None or not bundle.text_encoder_path.is_file():
        return False, f"Missing text encoder artifact ({WAN_TEXT_ENCODER_FILE})"
    if bundle.text_encoder_path.stat().st_size <= 0:
        return False, f"Empty text encoder artifact ({WAN_TEXT_ENCODER_FILE})"
    if bundle.text_encoder_path.suffix == ".safetensors":
        ok, reason = _verify_safetensors_header(bundle.text_encoder_path, "text encoder")
        if not ok:
            return False, reason
    if bundle.vae_path is None or not bundle.vae_path.is_file():
        return False, f"Missing VAE artifact ({WAN_VAE_FILE})"
    if bundle.vae_path.stat().st_size <= 0:
        return False, f"Empty VAE artifact ({WAN_VAE_FILE})"
    if bundle.vae_path.suffix == ".safetensors":
        ok, reason = _verify_safetensors_header(bundle.vae_path, "VAE")
        if not ok:
            return False, reason
    if not _has_wan_tokenizer(bundle):
        return False, "Missing Wan 2.1 tokenizer files (tokenizer_config.json / spiece.model)."
    return True, None


def validate_wan_model(quant: str | None = None) -> tuple[bool, str | None, WanModelBundle | None]:
    """Discover and validate a local Wan 2.1 GGUF bundle before video generation."""
    active_quant = quant or DEFAULT_WAN_QUANT
    if active_quant not in WAN_QUANT_SPECS:
        return False, f"Unsupported Wan 2.1 quantization: {active_quant}", None
    bundle = discover_wan_model(active_quant)
    if bundle is None:
        spec = WAN_QUANT_SPECS[active_quant]
        return (
            False,
            f"Wan 2.1 ({active_quant}) is not downloaded. Place {spec['file']}, "
            f"{WAN_TEXT_ENCODER_FILE}, and {WAN_VAE_FILE} in {wan_models_dir()} or install it from Settings > Models.",
            None,
        )
    ok, reason = verify_wan_bundle(bundle)
    if not ok:
        return False, reason, None
    return True, None, bundle


def is_wan_installed(quant: str | None = None) -> bool:
    bundle = discover_wan_model(quant)
    if bundle is None:
        return False
    ok, _reason = verify_wan_bundle(bundle)
    return ok


def wan_status(quant: str | None = None) -> dict[str, Any]:
    """Return installation, quant, and memory preflight status for Wan 2.1 GGUF."""
    active_quant = quant if quant in WAN_QUANT_SPECS else DEFAULT_WAN_QUANT
    spec = WAN_QUANT_SPECS[active_quant]
    installed_quants: list[str] = []
    missing_reason: str | None = None

    for q in WAN_QUANTS:
        bundle = discover_wan_model(q)
        if bundle is not None:
            ok, reason = verify_wan_bundle(bundle)
            if ok:
                installed_quants.append(q)
            elif q == active_quant:
                missing_reason = reason

    if active_quant not in installed_quants and missing_reason is None:
        missing_reason = (
            f"Place {spec['file']}, {WAN_TEXT_ENCODER_FILE}, and {WAN_VAE_FILE} "
            f"in {wan_models_dir()}."
        )

    preflight = memory_budget.preflight_video_memory(
        required_vram_gb=spec["vram_gb"],
        required_ram_gb=spec["ram_gb"],
    )
    return {
        "id": WAN_PROVIDER_ID,
        "name": WAN_DISPLAY_NAME,
        "local": True,
        "ready": bool(installed_quants) and (quant is None or active_quant in installed_quants),
        "selected_quant": active_quant if active_quant in installed_quants else (installed_quants[0] if installed_quants else active_quant),
        "installed_quants": installed_quants,
        "quants": [
            {
                "quant": q,
                "file": q_spec["file"],
                "size_gb": q_spec["size_gb"],
                "installed": q in installed_quants,
            }
            for q, q_spec in WAN_QUANT_SPECS.items()
        ],
        "models_dir": str(wan_models_dir()),
        "loaded": _WAN_LOADED is not None,
        "reason": None if installed_quants else missing_reason,
        "memory_preflight": preflight,
    }


def _ensure_wan_configs(root: Path) -> Path:
    """Write local Wan 2.1 1.3B transformer and VAE configs so diffusers never hits hf.co."""
    import json

    cfg_root = root / ".diffusers-config"
    transformer_dir = cfg_root / "transformer"
    vae_dir = cfg_root / "vae"
    transformer_dir.mkdir(parents=True, exist_ok=True)
    vae_dir.mkdir(parents=True, exist_ok=True)

    transformer_cfg = transformer_dir / "config.json"
    if not transformer_cfg.is_file():
        transformer_cfg.write_text(
            json.dumps(
                {
                    "_class_name": "WanTransformer3DModel",
                    "patch_size": [1, 2, 2],
                    "num_attention_heads": 12,
                    "attention_head_dim": 128,
                    "in_channels": 16,
                    "out_channels": 16,
                    "text_dim": 4096,
                    "freq_dim": 256,
                    "ffn_dim": 8960,
                    "num_layers": 30,
                    "cross_attn_norm": True,
                    "qk_norm": "rms_norm_across_heads",
                    "eps": 1e-6,
                    "rope_max_seq_len": 1024,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    vae_cfg = vae_dir / "config.json"
    if not vae_cfg.is_file():
        vae_cfg.write_text(
            json.dumps(
                {
                    "_class_name": "AutoencoderKLWan",
                    "base_dim": 96,
                    "z_dim": 16,
                    "dim_mult": [1, 2, 4, 4],
                    "num_res_blocks": 2,
                    "attn_scales": [],
                    "temperal_downsample": [False, True, True],
                    "dropout": 0.0,
                    "in_channels": 3,
                    "out_channels": 3,
                    "scale_factor_temporal": 4,
                    "scale_factor_spatial": 8,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    return cfg_root


def _resolve_wan_tokenizer_dir(bundle: WanModelBundle) -> Path:
    for candidate in (bundle.root_dir, bundle.root_dir / "tokenizer"):
        if (candidate / "tokenizer_config.json").is_file() or (candidate / "spiece.model").is_file():
            return candidate
    for snap in _snapshot_dirs("Wan-AI/Wan2.1-T2V-1.3B-Diffusers"):
        tok = Path(snap) / "tokenizer"
        if (tok / "tokenizer_config.json").is_file() or (tok / "spiece.model").is_file():
            return tok
    raise RuntimeError(
        "Wan 2.1 tokenizer files are missing. Re-install Wan 2.1 1.3B GGUF from Settings > Models > Video."
    )


def _create_wan_pipeline(bundle: WanModelBundle) -> Any:
    """Instantiate the local Wan 2.1 GGUF diffusion pipeline without network access."""
    import torch
    from diffusers import (
        AutoencoderKLWan,
        FlowMatchEulerDiscreteScheduler,
        GGUFQuantizationConfig,
        WanPipeline,
        WanTransformer3DModel,
    )
    from safetensors.torch import load_file
    from transformers import AutoTokenizer, UMT5Config, UMT5EncoderModel

    device = (
        "cuda"
        if torch.cuda.is_available()
        else ("mps" if torch.backends.mps.is_available() else "cpu")
    )
    dtype = torch.bfloat16 if device != "cpu" else torch.float32
    cfg_root = _ensure_wan_configs(bundle.root_dir)
    transformer = WanTransformer3DModel.from_single_file(
        str(bundle.model_path),
        config=str(cfg_root),
        subfolder="transformer",
        quantization_config=GGUFQuantizationConfig(compute_dtype=dtype),
        torch_dtype=dtype,
        local_files_only=True,
    )
    vae = AutoencoderKLWan.from_single_file(
        str(bundle.vae_path),
        config=str(cfg_root),
        subfolder="vae",
        local_files_only=True,
    )
    umt5_config = UMT5Config(
        vocab_size=256384,
        d_model=4096,
        d_kv=64,
        d_ff=10240,
        num_layers=24,
        num_heads=64,
        relative_attention_num_buckets=32,
        relative_attention_max_distance=128,
        dropout_rate=0.1,
        layer_norm_epsilon=1e-6,
        feed_forward_proj="gated-gelu",
        tie_word_embeddings=False,
    )
    text_encoder = UMT5EncoderModel(umt5_config)
    state_dict = load_file(str(bundle.text_encoder_path))
    text_encoder.load_state_dict(state_dict, strict=False, assign=True)
    text_encoder = text_encoder.to(dtype=dtype)

    tokenizer_dir = _resolve_wan_tokenizer_dir(bundle)
    tokenizer = AutoTokenizer.from_pretrained(
        str(tokenizer_dir),
        local_files_only=True,
        trust_remote_code=False,
    )
    scheduler = FlowMatchEulerDiscreteScheduler(shift=5.0)
    pipe = WanPipeline(
        tokenizer=tokenizer,
        text_encoder=text_encoder,
        vae=vae,
        scheduler=scheduler,
        transformer=transformer,
    )
    if device == "cuda":
        pipe.enable_model_cpu_offload()
    else:
        pipe.to(device)
    return pipe


def load_wan_pipeline(quant: str = DEFAULT_WAN_QUANT) -> dict[str, Any]:
    """Discover, verify, and load local Wan 2.1 GGUF weights into memory."""
    global _WAN_LOADED
    if quant not in WAN_QUANT_SPECS:
        raise ValueError(f"Unsupported Wan 2.1 quantization: {quant!r}")
    with _WAN_LOCK:
        if _WAN_LOADED is not None and _WAN_LOADED.get("quant") == quant:
            return _WAN_LOADED
        if _WAN_LOADED is not None:
            _WAN_LOADED = None
            gc.collect()

        bundle = discover_wan_model(quant)
        if bundle is None:
            raise RuntimeError(
                f"Wan 2.1 ({quant}) weights were not found in {wan_models_dir()}."
            )
        ok, reason = verify_wan_bundle(bundle)
        if not ok:
            raise RuntimeError(reason or "Wan 2.1 GGUF bundle verification failed.")

        # Reclaim VRAM/RAM held by resident TTS or planner models before probing
        # free memory and loading Wan 2.1.
        unload_planner_model()
        try:
            from services.engine_memory import evict_all_engines_sync

            evict_all_engines_sync()
        except Exception:
            pass

        spec = WAN_QUANT_SPECS[quant]
        memory_budget.log_if_low(f"Wan 2.1 ({quant})", headroom_gb=spec["vram_gb"])

        try:
            pipeline = _create_wan_pipeline(bundle)
        except ImportError as exc:
            raise RuntimeError(
                "Local Wan 2.1 GGUF runtime requires diffusers with GGUF support and torch."
            ) from exc

        _WAN_LOADED = {
            "quant": quant,
            "bundle": bundle,
            "pipeline": pipeline,
        }
        return _WAN_LOADED


def unload_planner_model() -> bool:
    """Unload the local Qwen Script & Scene planner to reclaim VRAM/RAM."""
    global _LOADED
    with _MODEL_LOCK:
        if _LOADED is None:
            return False
        _LOADED = None
    gc.collect()
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass
    return True


def unload_wan_pipeline() -> bool:
    """Unload the cached Wan 2.1 GGUF pipeline and reclaim memory."""
    global _WAN_LOADED
    with _WAN_LOCK:
        if _WAN_LOADED is None:
            return False
        _WAN_LOADED = None
    gc.collect()
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass
    return True


def generate_wan_video(
    prompt: str,
    output_path: Path,
    *,
    style_id: str | None = None,
    quant: str = DEFAULT_WAN_QUANT,
    width: int = 832,
    height: int = 480,
    num_frames: int = 81,
    fps: int = 16,
    seed: int | None = None,
) -> Path:
    """Generate a 480p fluid-motion video clip locally via Wan 2.1 GGUF."""
    loaded = load_wan_pipeline(quant)
    pipeline = loaded["pipeline"]
    styled_prompt = prompt.strip()
    if style_id:
        styled_prompt = f"[{style_id} style, fluid motion, high detail] {styled_prompt}"

    import torch
    from diffusers.utils import export_to_video

    generator = None
    if seed is not None:
        generator = torch.Generator().manual_seed(seed)

    result = pipeline(
        prompt=styled_prompt,
        height=height,
        width=width,
        num_frames=num_frames,
        generator=generator,
    )
    frames = result.frames[0]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    export_to_video(frames, str(output_path), fps=fps)
    return output_path

"""In-process local language model used to plan template-backed animations."""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from services.hf_revisions import revision_for
from services.model_catalogue import (
    KNOWN_MODELS,
    _snapshot_dirs,
    model_key,
    snapshot_is_complete,
)

MODEL_ID = "Qwen/Qwen2.5-1.5B-Instruct"
PROVIDER_ID = "animestudio-local"
DISPLAY_NAME = "AnimeStudio Local (Qwen2.5 1.5B)"
_MODEL_SPEC = next((model for model in KNOWN_MODELS if model_key(model) == MODEL_ID), None)
_MODEL_LOCK = threading.Lock()
_LOADED: tuple[Any, Any, str] | None = None


def model_snapshot() -> Path | None:
    """Return the complete, pinned model snapshot without contacting the Hub."""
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

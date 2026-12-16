import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import torch

from services import animation_local_model


def test_model_snapshot_requires_the_pinned_complete_catalogue_snapshot(monkeypatch, tmp_path):
    revision = "a" * 40
    valid_snapshot = tmp_path / revision
    incomplete_snapshot = tmp_path / ("b" * 40)
    monkeypatch.setattr(animation_local_model, "_MODEL_SPEC", {"repo_id": animation_local_model.MODEL_ID})
    monkeypatch.setattr(animation_local_model, "revision_for", lambda repo_id: revision)
    monkeypatch.setattr(
        animation_local_model,
        "_snapshot_dirs",
        lambda repo_id: [str(incomplete_snapshot), str(valid_snapshot)],
    )
    monkeypatch.setattr(
        animation_local_model,
        "snapshot_is_complete",
        lambda model, path: Path(path) == valid_snapshot,
    )

    assert animation_local_model.model_snapshot() == valid_snapshot


def test_runtime_load_is_local_and_disallows_remote_model_code(monkeypatch, tmp_path):
    calls = {}

    class FakeTokenizer:
        @classmethod
        def from_pretrained(cls, path, **kwargs):
            calls["tokenizer"] = (path, kwargs)
            return cls()

    class FakeModel:
        @classmethod
        def from_pretrained(cls, path, **kwargs):
            calls["model"] = (path, kwargs)
            return cls()

        def to(self, device):
            calls["device"] = device
            return self

        def eval(self):
            calls["eval"] = True

    transformers = ModuleType("transformers")
    transformers.AutoTokenizer = FakeTokenizer
    transformers.AutoModelForCausalLM = FakeModel
    monkeypatch.setitem(sys.modules, "transformers", transformers)
    monkeypatch.setattr(animation_local_model, "model_snapshot", lambda: tmp_path)
    monkeypatch.setattr(animation_local_model, "_LOADED", None)
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    monkeypatch.setattr(torch.backends.mps, "is_available", lambda: False)

    tokenizer, model, device = animation_local_model._load_runtime()

    assert device == "cpu"
    assert isinstance(tokenizer, FakeTokenizer)
    assert isinstance(model, FakeModel)
    for kind in ("tokenizer", "model"):
        assert calls[kind][0] == tmp_path
        assert calls[kind][1]["local_files_only"] is True
        assert calls[kind][1]["trust_remote_code"] is False
    assert calls["model"][1]["use_safetensors"] is True


def _write_fake_wan_bundle(root: Path, quant: str = "Q4_K_M") -> Path:
    root.mkdir(parents=True, exist_ok=True)
    gguf = root / animation_local_model.WAN_QUANT_SPECS[quant]["file"]
    gguf.write_bytes(b"GGUF\x03\x00\x00\x00")
    valid_st = (2).to_bytes(8, "little") + b"{}"
    (root / animation_local_model.WAN_TEXT_ENCODER_FILE).write_bytes(valid_st)
    (root / animation_local_model.WAN_VAE_FILE).write_bytes(valid_st)
    (root / "tokenizer_config.json").write_text("{}", encoding="utf-8")
    return gguf


def test_wan_discovery_and_verification(monkeypatch, tmp_path):
    monkeypatch.setenv("ANIMESTUDIO_WAN_MODEL", str(tmp_path))
    _write_fake_wan_bundle(tmp_path, "Q4_K_M")

    bundle = animation_local_model.discover_wan_model("Q4_K_M")
    assert bundle is not None
    assert bundle.quant == "Q4_K_M"
    assert bundle.source == "local_dir"
    ok, reason = animation_local_model.verify_wan_bundle(bundle)
    assert ok is True
    assert reason is None

    # Corrupt GGUF magic header should fail verification.
    bundle.model_path.write_bytes(b"BAD!")
    ok, reason = animation_local_model.verify_wan_bundle(bundle)
    assert ok is False
    assert "Invalid GGUF header" in (reason or "")


def test_wan_load_and_unload(monkeypatch, tmp_path):
    monkeypatch.setenv("ANIMESTUDIO_WAN_MODEL", str(tmp_path))
    _write_fake_wan_bundle(tmp_path, "Q5_K_M")
    monkeypatch.setattr(animation_local_model, "_WAN_LOADED", None)
    monkeypatch.setattr(
        animation_local_model,
        "_create_wan_pipeline",
        lambda bundle: SimpleNamespace(bundle=bundle),
    )

    loaded = animation_local_model.load_wan_pipeline("Q5_K_M")
    assert loaded["quant"] == "Q5_K_M"
    assert animation_local_model.wan_status("Q5_K_M")["loaded"] is True
    assert animation_local_model.unload_wan_pipeline() is True
    assert animation_local_model.unload_wan_pipeline() is False


def test_script_scene_local_path_and_plan_scene_script(monkeypatch, tmp_path):
    (tmp_path / "config.json").write_text('{"model_type": "qwen2"}', encoding="utf-8")
    (tmp_path / "model.safetensors").write_bytes(b"weights")
    (tmp_path / "tokenizer.json").write_text("{}", encoding="utf-8")
    monkeypatch.setenv("ANIMESTUDIO_SCRIPT_SCENE_MODEL", str(tmp_path))

    assert animation_local_model.model_snapshot() == tmp_path

    monkeypatch.setattr(
        animation_local_model,
        "generate_completion",
        lambda **_kwargs: '{"visual_prompt": "A glowing lantern in mist", "narration": "Night falls.", "captions": ["Night falls."]}',
    )
    plan = animation_local_model.plan_scene_script("kurzgesagt", "Lantern in mist")
    assert plan == {
        "visual_prompt": "A glowing lantern in mist",
        "narration": "Night falls.",
        "captions": ["Night falls."],
    }


def test_available_memory_includes_cuda_cached_free_blocks(monkeypatch):
    from services import memory_budget

    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    monkeypatch.setattr(torch.cuda, "mem_get_info", lambda: (0, 8 * 1024**3))
    monkeypatch.setattr(torch.cuda, "memory_reserved", lambda: 4 * 1024**3)
    monkeypatch.setattr(torch.cuda, "memory_allocated", lambda: 1 * 1024**3)

    mem = memory_budget.available_memory()
    assert mem["vram_free_gb"] == 3.0
    assert mem["vram_total_gb"] == 8.0


def test_wan_load_evicts_resident_models_before_memory_check(monkeypatch, tmp_path):
    monkeypatch.setenv("ANIMESTUDIO_WAN_MODEL", str(tmp_path))
    _write_fake_wan_bundle(tmp_path, "Q4_K_M")
    monkeypatch.setattr(animation_local_model, "_WAN_LOADED", None)

    order = []
    monkeypatch.setattr(animation_local_model, "unload_planner_model", lambda: order.append("planner") or True)
    monkeypatch.setattr("services.engine_memory.evict_all_engines_sync", lambda: order.append("engines") or ["omnivoice"])
    monkeypatch.setattr(animation_local_model.memory_budget, "log_if_low", lambda *_a, **_kw: order.append("memory_check"))
    monkeypatch.setattr(animation_local_model, "_create_wan_pipeline", lambda bundle: order.append("create") or SimpleNamespace(bundle=bundle))

    animation_local_model.load_wan_pipeline("Q4_K_M")
    assert order == ["planner", "engines", "memory_check", "create"]
    animation_local_model.unload_wan_pipeline()


def test_create_wan_pipeline_avoids_vae_to_dtype_cast_warning(monkeypatch, tmp_path):
    vae_calls = []

    class FakePipe:
        def enable_model_cpu_offload(self):
            return None

        def to(self, _device):
            return self

    diffusers_mod = ModuleType("diffusers")
    diffusers_mod.GGUFQuantizationConfig = lambda **kw: kw
    diffusers_mod.FlowMatchEulerDiscreteScheduler = lambda **kw: SimpleNamespace(**kw)
    diffusers_mod.WanTransformer3DModel = SimpleNamespace(from_single_file=lambda *_a, **_kw: SimpleNamespace())
    diffusers_mod.AutoencoderKLWan = SimpleNamespace(
        from_single_file=lambda *_a, **kw: vae_calls.append(kw) or SimpleNamespace()
    )
    diffusers_mod.WanPipeline = lambda **kw: FakePipe()

    safetensors_torch = ModuleType("safetensors.torch")
    safetensors_torch.load_file = lambda *_a, **_kw: {}
    safetensors_mod = ModuleType("safetensors")
    safetensors_mod.torch = safetensors_torch

    class FakeUMT5:
        def __init__(self, _cfg):
            pass

        def load_state_dict(self, *_a, **_kw):
            pass

        def to(self, **_kw):
            return self

    transformers_mod = ModuleType("transformers")
    transformers_mod.AutoTokenizer = SimpleNamespace(from_pretrained=lambda *_a, **_kw: SimpleNamespace())
    transformers_mod.UMT5Config = lambda **kw: SimpleNamespace(**kw)
    transformers_mod.UMT5EncoderModel = FakeUMT5

    monkeypatch.setitem(sys.modules, "diffusers", diffusers_mod)
    monkeypatch.setitem(sys.modules, "safetensors", safetensors_mod)
    monkeypatch.setitem(sys.modules, "safetensors.torch", safetensors_torch)
    monkeypatch.setitem(sys.modules, "transformers", transformers_mod)

    (tmp_path / "tokenizer_config.json").write_text("{}", encoding="utf-8")
    bundle = animation_local_model.WanModelBundle(
        quant="Q4_K_M",
        model_path=tmp_path / "m.gguf",
        text_encoder_path=tmp_path / "te.safetensors",
        vae_path=tmp_path / "vae.safetensors",
        root_dir=tmp_path,
        source="local_dir",
    )

    animation_local_model._create_wan_pipeline(bundle)
    assert len(vae_calls) == 1
    assert "torch_dtype" not in vae_calls[0]


def test_validate_wan_model_rejects_missing_corrupt_and_incomplete_and_allows_valid(monkeypatch, tmp_path):
    monkeypatch.setenv("ANIMESTUDIO_WAN_MODEL", str(tmp_path))
    monkeypatch.setattr(animation_local_model, "_snapshot_dirs", lambda _repo: [])

    # 1. Missing model
    ok, reason, bundle = animation_local_model.validate_wan_model("Q4_K_M")
    assert ok is False
    assert bundle is None
    assert "not downloaded" in (reason or "")

    # 2. Valid downloaded bundle
    _write_fake_wan_bundle(tmp_path, "Q4_K_M")
    ok, reason, bundle = animation_local_model.validate_wan_model("Q4_K_M")
    assert ok is True
    assert reason is None
    assert bundle is not None

    # 3. Corrupted/truncated safetensors VAE header
    vae_path = tmp_path / animation_local_model.WAN_VAE_FILE
    vae_path.write_bytes(b"\xff\x00\x00\x00\x00\x00\x00\x00{}")
    ok, reason, _ = animation_local_model.validate_wan_model("Q4_K_M")
    assert ok is False
    assert "Corrupted or incomplete VAE" in (reason or "")

    # 4. Missing tokenizer
    _write_fake_wan_bundle(tmp_path, "Q4_K_M")
    (tmp_path / "tokenizer_config.json").unlink()
    ok, reason, _ = animation_local_model.validate_wan_model("Q4_K_M")
    assert ok is False
    assert "tokenizer" in (reason or "").lower()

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
    (root / animation_local_model.WAN_TEXT_ENCODER_FILE).write_bytes(b"te")
    (root / animation_local_model.WAN_VAE_FILE).write_bytes(b"vae")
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

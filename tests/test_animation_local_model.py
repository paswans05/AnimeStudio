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

from services import animation_renderer


def test_renderer_requires_an_existing_local_runtime(monkeypatch, tmp_path):
    browser = tmp_path / "chrome.exe"
    browser.write_bytes(b"browser")
    node = tmp_path / "electron.exe"
    node.write_bytes(b"electron")
    monkeypatch.setenv("ANIMESTUDIO_NODE_BINARY", str(node))
    monkeypatch.setenv("ANIMESTUDIO_HYPERFRAMES_CLI", str(tmp_path / "hyperframes.mjs"))
    monkeypatch.setattr(animation_renderer, "find_installed_browser", lambda: str(browser))
    monkeypatch.setattr(animation_renderer, "find_ffmpeg", lambda: str(tmp_path / "ffmpeg.exe"))

    env, resolved_browser = animation_renderer.renderer_environment()

    assert resolved_browser == str(browser)
    assert env["ELECTRON_RUN_AS_NODE"] == "1"
    assert env["HYPERFRAMES_NO_TELEMETRY"] == "1"
    assert env["DO_NOT_TRACK"] == "1"
    assert env["FFMPEG_PATH"] == str(tmp_path / "ffmpeg.exe")


def test_browser_override_must_point_to_an_existing_file(monkeypatch, tmp_path):
    missing = tmp_path / "missing-chrome.exe"
    monkeypatch.setenv("HYPERFRAMES_BROWSER_PATH", str(missing))

    assert animation_renderer.find_installed_browser() is None


def test_renderer_status_explains_missing_prerequisites(monkeypatch):
    def unavailable():
        raise animation_renderer.RendererUnavailable("Install a browser.")

    monkeypatch.setattr(animation_renderer, "renderer_environment", unavailable)

    assert animation_renderer.renderer_status() == {
        "available": False,
        "reason": "Install a browser.",
        "browser": None,
    }


def test_wan_renderer_status_and_composite(monkeypatch, tmp_path):
    ffmpeg = tmp_path / "ffmpeg"
    ffmpeg.write_bytes(b"ffmpeg")
    monkeypatch.setattr(animation_renderer, "find_ffmpeg", lambda: str(ffmpeg))
    assert animation_renderer.wan_renderer_status() == {
        "available": True,
        "reason": None,
        "ffmpeg": "ffmpeg",
    }

    raw = tmp_path / "raw.mp4"
    raw.write_bytes(b"raw")
    audio = tmp_path / "voice.wav"
    audio.write_bytes(b"wav")
    subs = tmp_path / "captions.srt"
    subs.write_text("1\n00:00:00,000 --> 00:00:01,000\nHi\n", encoding="utf-8")
    out = tmp_path / "out.mp4"
    recorded = {}

    def fake_run(cmd, **_kwargs):
        recorded["cmd"] = cmd
        out.write_bytes(b"mp4")
        return type("Proc", (), {"returncode": 0, "stderr": ""})()

    monkeypatch.setattr(animation_renderer.subprocess, "run", fake_run)
    result = animation_renderer.composite_wan_video(
        str(ffmpeg),
        raw,
        out,
        target_duration=4.0,
        source_duration=5.0,
        audio_path=audio,
        subtitle_path=subs,
    )
    assert result == out
    assert "-c:a" in recorded["cmd"]
    assert "aac" in recorded["cmd"]
    assert any("subtitles=" in arg for arg in recorded["cmd"])


def test_renderer_falls_back_to_repo_hyperframes_when_env_unset(monkeypatch, tmp_path):
    monkeypatch.delenv("ANIMESTUDIO_NODE_BINARY", raising=False)
    monkeypatch.delenv("ANIMESTUDIO_HYPERFRAMES_CLI", raising=False)
    cli = tmp_path / "electron" / "node_modules" / "hyperframes" / "bin" / "hyperframes.mjs"
    cli.parent.mkdir(parents=True)
    cli.write_text("// cli", encoding="utf-8")
    node = tmp_path / "node.exe"
    node.write_bytes(b"node")
    monkeypatch.setattr(animation_renderer.shutil, "which", lambda name: str(node) if name == "node" else None)

    resolved_node, resolved_cli = animation_renderer._discover_node_and_hyperframes(repo_root=tmp_path)
    assert resolved_node == str(node)
    assert resolved_cli == str(cli)

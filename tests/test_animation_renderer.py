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

"""Local-only HyperFrames runtime discovery and process environment."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from services.ffmpeg_utils import find_ffmpeg


class RendererUnavailable(RuntimeError):
    pass


def find_installed_browser() -> str | None:
    override = os.environ.get("HYPERFRAMES_BROWSER_PATH", "").strip()
    if override:
        return override if Path(override).is_file() else None

    candidates: list[str] = []
    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA", "")
        program_files = os.environ.get("ProgramW6432") or os.environ.get("PROGRAMFILES") or r"C:\Program Files"
        program_files_x86 = os.environ.get("PROGRAMFILES(X86)") or r"C:\Program Files (x86)"
        candidates.extend(
            [
                os.path.join(program_files, "Google", "Chrome", "Application", "chrome.exe"),
                os.path.join(program_files_x86, "Google", "Chrome", "Application", "chrome.exe"),
                os.path.join(local_app_data, "Google", "Chrome", "Application", "chrome.exe"),
                os.path.join(program_files, "Microsoft", "Edge", "Application", "msedge.exe"),
                os.path.join(program_files_x86, "Microsoft", "Edge", "Application", "msedge.exe"),
                os.path.join(local_app_data, "Microsoft", "Edge", "Application", "msedge.exe"),
            ]
        )
        command_names = ("chrome", "msedge", "chromium")
    elif sys.platform == "darwin":
        candidates.extend(
            [
                "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                "/Applications/Chromium.app/Contents/MacOS/Chromium",
            ]
        )
        command_names = ("google-chrome", "chromium", "microsoft-edge")
    else:
        candidates.extend(
            [
                "/usr/bin/google-chrome",
                "/usr/bin/google-chrome-stable",
                "/usr/bin/chromium",
                "/usr/bin/chromium-browser",
                "/snap/bin/chromium",
            ]
        )
        command_names = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")

    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return candidate
    for command in command_names:
        candidate = shutil.which(command)
        if candidate and Path(candidate).is_file():
            return candidate
    return None


def renderer_environment() -> tuple[dict[str, str], str]:
    node_binary = os.environ.get("ANIMESTUDIO_NODE_BINARY", "").strip()
    hyperframes_cli = os.environ.get("ANIMESTUDIO_HYPERFRAMES_CLI", "").strip()
    if not node_binary or not Path(node_binary).is_file() or not hyperframes_cli:
        raise RendererUnavailable("The bundled HyperFrames renderer is not available.")

    browser = find_installed_browser()
    if not browser:
        raise RendererUnavailable(
            "Install Chrome, Chromium, or Microsoft Edge to enable local animation rendering."
        )

    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise RendererUnavailable("The local FFmpeg runtime is not available.")

    env = dict(os.environ)
    env["ANIMESTUDIO_NODE_BINARY"] = node_binary
    env["ANIMESTUDIO_HYPERFRAMES_CLI"] = hyperframes_cli
    env["ELECTRON_RUN_AS_NODE"] = "1"
    env["HYPERFRAMES_NO_TELEMETRY"] = "1"
    env["DO_NOT_TRACK"] = "1"
    env["HYPERFRAMES_BROWSER_PATH"] = browser
    env["FFMPEG_PATH"] = ffmpeg
    env["PATH"] = os.path.dirname(ffmpeg) + os.pathsep + env.get("PATH", "")
    return env, browser


def renderer_status() -> dict[str, str | bool | None]:
    try:
        _env, browser = renderer_environment()
    except RendererUnavailable as exc:
        return {"available": False, "reason": str(exc), "browser": None}
    return {
        "available": True,
        "reason": None,
        "browser": Path(browser).name,
    }

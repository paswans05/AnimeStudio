"""Local-only HyperFrames runtime discovery and process environment."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from services.ffmpeg_utils import find_ffmpeg, local_inputs_only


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


def _discover_node_and_hyperframes(repo_root: Path | None = None) -> tuple[str, str]:
    """Resolve Node/Electron binary and HyperFrames CLI from env or repo dev tree."""
    node_binary = os.environ.get("ANIMESTUDIO_NODE_BINARY", "").strip()
    if not node_binary or not Path(node_binary).is_file():
        node_binary = shutil.which("node") or ""

    hyperframes_cli = os.environ.get("ANIMESTUDIO_HYPERFRAMES_CLI", "").strip()
    if not hyperframes_cli:
        root = repo_root or Path(__file__).resolve().parents[2]
        candidates = (
            root / "electron" / "node_modules" / "hyperframes" / "bin" / "hyperframes.mjs",
            root / "node_modules" / "hyperframes" / "bin" / "hyperframes.mjs",
        )
        hyperframes_cli = next((str(p) for p in candidates if p.is_file()), "")

    return node_binary, hyperframes_cli


def renderer_environment() -> tuple[dict[str, str], str]:
    node_binary, hyperframes_cli = _discover_node_and_hyperframes()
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


def wan_renderer_environment() -> str:
    """Return local FFmpeg path required to composite/upscale Wan 2.1 clips."""
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise RendererUnavailable("The local FFmpeg runtime is not available.")
    return ffmpeg


def wan_renderer_status() -> dict[str, str | bool | None]:
    """Status of the local FFmpeg compositing runtime for Wan 2.1."""
    try:
        ffmpeg = wan_renderer_environment()
    except RendererUnavailable as exc:
        return {"available": False, "reason": str(exc)}
    return {"available": True, "reason": None, "ffmpeg": Path(ffmpeg).name}


def composite_wan_video(
    ffmpeg_bin: str,
    raw_video: Path,
    output_path: Path,
    *,
    width: int = 832,
    height: int = 480,
    target_duration: float | None = None,
    source_duration: float | None = None,
    audio_path: Path | None = None,
    subtitle_path: Path | None = None,
) -> Path:
    """Scale/upscale a local Wan 2.1 clip and optionally mux voiceover & captions."""
    filters: list[str] = [
        f"scale={width}:{height}:flags=lanczos:force_original_aspect_ratio=decrease",
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2",
    ]
    if (
        target_duration is not None
        and target_duration > 0
        and source_duration is not None
        and source_duration > 0
        and abs(source_duration - target_duration) > 0.05
    ):
        pts_scale = target_duration / source_duration
        filters.append(f"setpts={pts_scale:.6f}*PTS")

    if subtitle_path is not None and subtitle_path.is_file():
        escaped = str(subtitle_path).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        filters.append(f"subtitles='{escaped}'")

    cmd: list[str] = [ffmpeg_bin, "-y", "-i", str(raw_video)]
    if audio_path is not None and audio_path.is_file():
        cmd.extend(["-i", str(audio_path)])

    cmd.extend(["-vf", ",".join(filters)])
    if target_duration is not None and target_duration > 0:
        cmd.extend(["-t", f"{target_duration:.3f}"])

    if audio_path is not None and audio_path.is_file():
        cmd.extend(["-map", "0:v:0", "-map", "1:a:0", "-c:a", "aac", "-shortest"])
    else:
        cmd.append("-an")

    cmd.extend(
        [
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(output_path),
        ]
    )

    safe_cmd = local_inputs_only(cmd, tool="ffmpeg")
    proc = subprocess.run(safe_cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not output_path.is_file() or output_path.stat().st_size == 0:
        raise RuntimeError(f"FFmpeg composite failed: {proc.stderr.strip() or 'unknown error'}")
    return output_path

"""PowerShell install commands must download the PowerShell installer script.

The repository does not own the upstream ``animestudio.sh`` installer host.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_POSIX_INSTALL = re.compile(
    r"irm\s+https://raw\.githubusercontent\.com/paswans05/AnimeStudio/main/scripts/install\.sh\s*\|"
)
# Release history records what older docs said; it is not instructions.
_SKIP = {"CHANGELOG.md"}


def _tracked_text_files() -> list[Path]:
    out = subprocess.run(
        ["git", "ls-files", "*.md", "*.mjs", "*.ps1", "*.ts", "*.tsx", "*.json"],
        cwd=_ROOT, capture_output=True, text=True, check=True,
    ).stdout.split()
    return [_ROOT / p for p in out if p not in _SKIP and not p.startswith("changelog.d/")]


def test_powershell_commands_use_the_powershell_installer():
    offenders = []
    for path in _tracked_text_files():
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if _POSIX_INSTALL.search(line):
                offenders.append(f"{path.relative_to(_ROOT)}:{number}")
    assert not offenders, (
        "use the repository's install.ps1, not install.sh: " + ", ".join(offenders)
    )

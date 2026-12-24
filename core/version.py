"""Centralized Semantic Versioning (SemVer) and module version registry for RTQI_SW."""

from pathlib import Path
import subprocess
from typing import Dict, Optional

APP_NAME = "RTQI_SW"
VERSION_MAJOR = 1
VERSION_MINOR = 0
VERSION_PATCH = 0
__version__ = f"{VERSION_MAJOR}.{VERSION_MINOR}.{VERSION_PATCH}"
BUILD_PHASE = "Phase-1"

MODULE_VERSIONS: Dict[str, str] = {
    "core": "1.0.0",
    "detection": "1.0.0",
    "sensors": "1.0.0",
    "storage": "1.0.0",
    "gui": "1.0.0",
}


def get_git_short_hash() -> Optional[str]:
    """Return short git commit hash if running inside a git repository."""
    try:
        root = Path(__file__).resolve().parent.parent
        if not (root / ".git").exists():
            return None
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(root),
            stderr=subprocess.DEVNULL,
            timeout=1.5,
        )
        return out.decode("utf-8").strip() or None
    except Exception:
        return None


def get_version_string(include_git: bool = True) -> str:
    """Return formatted version string, e.g. 'RTQI_SW v1.0.0 (Phase-1)'."""
    base = f"{APP_NAME} v{__version__} ({BUILD_PHASE})"
    if include_git:
        git_hash = get_git_short_hash()
        if git_hash:
            return f"{base} [{git_hash}]"
    return base

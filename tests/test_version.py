"""Tests for centralized SemVer version tracking across modules, DB, and VERSION file."""

from pathlib import Path
import core
import detection
import gui
import sensors
import storage
from core.version import MODULE_VERSIONS, __version__, get_version_string
from storage.database import DatabaseManager


def test_version_file_matches_core_version():
    version_text = Path("VERSION").read_text(encoding="utf-8").strip()
    assert version_text == __version__


def test_all_packages_expose_version():
    assert core.__version__ == __version__
    assert detection.__version__ == MODULE_VERSIONS["detection"]
    assert sensors.__version__ == MODULE_VERSIONS["sensors"]
    assert storage.__version__ == MODULE_VERSIONS["storage"]
    assert gui.__version__ == MODULE_VERSIONS["gui"]
    assert f"v{__version__}" in get_version_string(include_git=False)


def test_session_records_app_version(tmp_path):
    db = DatabaseManager(str(tmp_path / "ver.db"))
    sid = db.create_session("test-dev", "static", "static", app_version=__version__)
    sessions = db.get_sessions()
    assert len(sessions) == 1
    assert sessions[0]["id"] == sid
    assert sessions[0]["app_version"] == __version__
    db.close()

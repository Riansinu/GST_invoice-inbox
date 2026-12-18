"""Release zips contain source/sample assets and exclude local state."""

import zipfile

from app import __version__
from scripts.build_release import build_release


def test_release_archive_includes_source_and_excludes_runtime_state(tmp_path) -> None:
    root = tmp_path / "repo"
    for path, body in {
        "app/__init__.py": "__version__ = '1.2.3'",
        "sample_data/example.pdf": "sample",
        "scripts/tool.py": "pass",
        "Dockerfile": "FROM python:slim",
        ".env.example": "SECRET_KEY=",
        ".env": "SECRET_KEY=do-not-include",
        "data/db.sqlite3": "db",
        ".git/config": "git",
        ".venv/pyvenv.cfg": "venv",
        "app/__pycache__/x.pyc": "cache",
    }.items():
        file = root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(body, encoding="utf-8")
    target = build_release(root, tmp_path / "dist")
    assert target.name == f"gst-invoice-inbox-{__version__}.zip"
    with zipfile.ZipFile(target) as archive:
        names = set(archive.namelist())
    assert "app/__init__.py" in names
    assert "sample_data/example.pdf" in names
    assert ".env.example" in names
    assert not any(name.startswith((".git/", ".venv/", "data/", "dist/")) for name in names)
    assert ".env" not in names
    assert "app/__pycache__/x.pyc" not in names

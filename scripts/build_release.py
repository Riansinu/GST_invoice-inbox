"""Build a versioned source archive without local secrets or runtime data."""

import argparse
import zipfile
from pathlib import Path

from app import __version__

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache",
                 ".mypy_cache", ".tox", "data", "dist"}
EXCLUDED_SUFFIXES = {".sqlite3", ".db", ".pyc", ".pyo"}


def release_files(root: Path = ROOT) -> list[Path]:
    """Return release inputs while excluding secrets, caches, databases, and runtime data."""
    candidates: set[Path] = set()
    for directory in ("app", "generator", "scripts", "sample_data", "tests", "docs"):
        path = root / directory
        if path.exists():
            candidates.update(item for item in path.rglob("*") if item.is_file())
    for name in ("Dockerfile", "docker-compose.yml", "docker-entrypoint.sh", ".dockerignore",
                 ".env.example", "pyproject.toml", "alembic.ini", "Makefile", "AGENTS.md",
                 "README.md", "CHANGELOG.md"):
        path = root / name
        if path.is_file():
            candidates.add(path)
    result = []
    for path in sorted(candidates):
        relative = path.relative_to(root)
        if any(part in EXCLUDED_DIRS for part in relative.parts):
            continue
        if path.name == ".env" or path.suffix.lower() in EXCLUDED_SUFFIXES:
            continue
        if path.name in {".DS_Store", "Thumbs.db"}:
            continue
        result.append(path)
    return result


def build_release(root: Path = ROOT, output_dir: Path | None = None) -> Path:
    """Write `dist/gst-invoice-inbox-<version>.zip` and return its path."""
    target_dir = output_dir or root / "dist"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"gst-invoice-inbox-{__version__}.zip"
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=8) as archive:
        for path in release_files(root):
            archive.write(path, path.relative_to(root).as_posix())
    return target


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    print(build_release(output_dir=args.output_dir))


if __name__ == "__main__":
    main()

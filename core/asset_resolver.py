"""Asset path resolution across scripts, working directories, and compiled binaries."""

from __future__ import annotations

import sys
from pathlib import Path


def get_asset_path(rel_or_name: str | Path) -> Path:
    """Resolve an asset path reliably regardless of cwd or binary build."""
    p = Path(rel_or_name)
    if p.is_absolute() and p.exists():
        return p

    str_p = str(p).replace("\\", "/")

    candidates: list[Path] = []

    # 1. Check relative to sys.executable (for compiled Nuitka / PyInstaller)
    if "__compiled__" in globals() or hasattr(sys, "__compiled__") or getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        candidates.append(exe_dir / p)
        if not str_p.startswith("assets"):
            candidates.append(exe_dir / "assets" / p)

    # 2. Check relative to project root (directory containing main.py)
    # core/asset_resolver.py -> parent is core -> parent is project root
    project_root = Path(__file__).resolve().parent.parent
    candidates.append(project_root / p)
    if not str_p.startswith("assets"):
        candidates.append(project_root / "assets" / p)

    # 3. Current working directory fallback
    candidates.append(Path.cwd() / p)
    if not str_p.startswith("assets"):
        candidates.append(Path.cwd() / "assets" / p)

    for cand in candidates:
        if cand.exists():
            return cand

    # Default to candidate within project root
    return project_root / p

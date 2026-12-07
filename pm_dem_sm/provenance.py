"""Provenance of written artefacts: creation time, code commit, JSON with numpy values.

Shared by the data-processing, training and prediction stages, whose
manifests record the commit their files were made with
(docs/data_provenance.md).
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

import numpy as np

from .config import REPO_ROOT

# --- Public functions --------------------------------------------------------


def provenance() -> dict:
    """Creation time (UTC), the code commit and whether tracked files were modified."""

    def git(*args):
        return subprocess.run(
            ["git", "-C", str(REPO_ROOT), *args], capture_output=True, text=True, check=False
        ).stdout.strip()

    return {
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "code_commit": git("rev-parse", "HEAD") or None,
        "code_dirty": bool(git("status", "--porcelain", "--untracked-files=no")),
    }


def write_json(path, data: dict) -> None:
    """Write ``data`` as indented JSON, numpy values converted."""
    Path(path).write_text(json.dumps(data, indent=2, default=_jsonable), encoding="utf-8")


# --- Private helper functions ------------------------------------------------


def _jsonable(value):
    """numpy scalars and arrays, and paths -> plain Python values."""
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, Path):
        return str(value)
    raise TypeError(f"not JSON serializable: {type(value).__name__}")

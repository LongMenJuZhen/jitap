"""读 pyproject.toml 的 version，避免硬编码。"""

from __future__ import annotations

import tomllib
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def get_version() -> str:
    """返回 pyproject.toml 里的 version。"""
    pyproject = Path(__file__).parent / "pyproject.toml"
    try:
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        return data.get("project", {}).get("version", "unknown")
    except Exception:
        return "unknown"

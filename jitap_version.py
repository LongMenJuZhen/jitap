"""读 pyproject.toml 的 version，避免硬编码。"""

from __future__ import annotations

import tomllib
from functools import lru_cache
from pathlib import Path

_VERSION: str | None = None


@lru_cache(maxsize=1)
def get_version() -> str:
    """返回 pyproject.toml 里的 version。"""
    global _VERSION
    if _VERSION is not None:
        return _VERSION
    # jitap_version.py 自身在项目根
    pyproject = Path(__file__).parent / "pyproject.toml"
    try:
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        _VERSION = data.get("project", {}).get("version", "unknown")
    except Exception:
        _VERSION = "unknown"
    return _VERSION

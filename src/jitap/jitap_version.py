"""运行时取 jitap 自身版本号。

优先 `importlib.metadata.version("jitap")`——这是 `pip install` 后唯一靠谱的方式
（pyproject.toml 不会进 wheel，源码树直跑也读不到）。兜底返回 `0.0.0+unknown`。
"""

from __future__ import annotations

from functools import lru_cache
from importlib.metadata import PackageNotFoundError, version


@lru_cache(maxsize=1)
def get_version() -> str:
    """返回当前安装的 jitap 版本。"""
    try:
        return version("jitap")
    except PackageNotFoundError:
        return "0.0.0+unknown"

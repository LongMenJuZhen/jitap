"""为脚本依赖自动建/复用 venv。

策略：
- dependencies 列表 → SHA1 hash → 映射到 venv 路径
  （<data_dir>/venvs/<hash>）
- 已存在的 venv 直接复用（不重装）
- 不存在的 venv：uv venv 创建 + uv pip install

不并发锁：TUI 同时按两次同一个脚本罕见；真冲突 uv 自己处理。
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class VenvInfo:
    """vnev 信息。"""
    path: Path
    python: Path  # 解释器绝对路径
    needs_install: bool  # 首次还是要装


def _hash_deps(dependencies: list[str], requires_python: str | None) -> str:
    """依赖列表 → 短 hash。同样的依赖列表复用同一个 venv。"""
    h = hashlib.sha1()
    h.update("\n".join(sorted(dependencies)).encode("utf-8"))
    if requires_python:
        h.update(b"\n")
        h.update(requires_python.encode("utf-8"))
    return h.hexdigest()[:12]


def venvs_root() -> Path:
    """jitap data_dir 下的 venvs 目录。"""
    from jitap.Memory.settings import get_paths
    return get_paths().data_dir / "venvs"


def venv_path_for(dependencies: list[str], requires_python: str | None) -> VenvInfo:
    """根据依赖列表算出 venv 路径 + python 路径。"""
    digest = _hash_deps(dependencies, requires_python)
    root = venvs_root()
    path = root / digest
    if os.name == "nt":
        python = path / "Scripts" / "python.exe"
    else:
        python = path / "bin" / "python"
    needs_install = not python.exists()
    return VenvInfo(path=path, python=python, needs_install=needs_install)


def _find_uv() -> str:
    """PATH 里找 uv.exe / uv。"""
    uv = shutil.which("uv")
    if uv:
        return uv
    raise RuntimeError(
        "找不到 uv 命令。jitap 依赖 uv 来管理运行时 venv。"
        "请先装 uv：https://docs.astral.sh/uv/"
    )


async def _run_uv(*args: str) -> tuple[int, str, str]:
    """异步跑 uv 子进程。"""
    uv = _find_uv()
    proc = await asyncio.create_subprocess_exec(
        uv, *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    return proc.returncode, stdout.decode("utf-8", errors="replace"), stderr.decode("utf-8", errors="replace")


async def ensure_venv(deps: list[str], requires_python: str | None = None) -> VenvInfo:
    """建或复用 venv，返回 venv info。"""
    info = venv_path_for(deps, requires_python)
    info.path.parent.mkdir(parents=True, exist_ok=True)
    if not info.needs_install:
        return info

    py = requires_python or "3.12"
    logger.info("[venv] creating %s with python=%s deps=%s", info.path, py, deps)
    rc, out, err = await _run_uv("venv", "--python", py, "--seed", str(info.path))
    if rc != 0:
        raise RuntimeError(f"uv venv 失败 (rc={rc}): {err.strip() or out.strip()}")

    rc, out, err = await _run_uv(
        "pip", "install", "--python", str(info.python), *deps,
    )
    if rc != 0:
        # 装失败 → 删 venv，让下次重试
        shutil.rmtree(info.path, ignore_errors=True)
        raise RuntimeError(f"uv pip install 失败 (rc={rc}): {err.strip() or out.strip()}")
    return info

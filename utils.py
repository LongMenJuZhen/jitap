"""
utils 模块 — 通用工具。

- ollama 检测与安装提示
"""

from __future__ import annotations

import shutil
import sys


def is_ollama_installed() -> bool:
    """检查 PATH 里有没有 ollama 命令。"""
    return shutil.which("ollama") is not None


def is_ollama_running(url: str = "http://localhost:11434") -> bool:
    """通过 HTTP 探针检查 ollama 服务在不在跑。

    Args:
        url: ollama 服务根 URL（不带 /api/version）。如果 cfg.llm.base_url 是
            http://localhost:11434/v1，本函数会自动剥掉 /v1 避免 404。
    """
    import urllib.request
    from urllib.error import URLError
    # 兼容 base_url 带 /v1 后缀的情况
    root = url.rstrip("/").removesuffix("/v1")
    try:
        req = urllib.request.Request(f"{root}/api/version")
        with urllib.request.urlopen(req, timeout=2) as resp:
            return resp.status == 200
    except (URLError, OSError, TimeoutError):
        return False


def _detect_linux_pkg_manager() -> str | None:
    """检测 Linux 发行版的包管理器。"""
    for pm, cmd in [
        ("pacman", "pacman"),
        ("apt", "apt"),
        ("dnf", "dnf"),
        ("yum", "yum"),
        ("zypper", "zypper"),
    ]:
        if shutil.which(cmd):
            return pm
    return None


def _ollama_install_hint() -> str:
    """根据系统给出 ollama 安装提示。"""
    if sys.platform == "win32":
        return "Windows: winget install Ollama.Ollama，或从 https://ollama.com/download 下载安装"
    if sys.platform == "darwin":
        return "macOS: brew install ollama，或从 https://ollama.com/download 下载安装"
    # Linux
    pm = _detect_linux_pkg_manager()
    if pm == "pacman":
        return "Arch Linux: sudo pacman -S ollama"
    return (
        "Linux: 请到 https://ollama.com/download 查看对应发行版的安装方式；"
        f"（检测到包管理器：{pm or '未知'}）"
    )


def check_ollama(url: str = "http://localhost:11434") -> tuple[bool, str]:
    """
    综合检查 ollama 状态。

    Returns:
        (ok, message)
    """
    # 先看服务在不在跑（PATH 里没有 ollama 但服务在跑的情况，比如 daemon）
    if is_ollama_running(url):
        return True, "ollama 正在运行"

    # 服务没起，再看命令有没有
    if is_ollama_installed():
        return False, "ollama 已安装但未运行，请执行 `ollama serve` 启动"

    # 都没有
    return False, f"未检测到 ollama。{_ollama_install_hint()}"


def ensure_ollama(warn_only: bool = True) -> bool:
    """
    启动时调用：检查 ollama，没准备好就打印警告。

    Args:
        warn_only: True 时只打印不抛出，False 时未就绪会返回 False

    Returns:
        True 表示 ollama 没问题，False 表示有问题
    """
    ok, msg = check_ollama()
    if not ok:
        print(f"[!] {msg}")
    return ok

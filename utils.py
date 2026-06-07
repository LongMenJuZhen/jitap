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
    """根据系统给出 ollama 安装提示（i18n）。"""
    from i18n import t as _t
    if sys.platform == "win32":
        return _t("ollama.install.windows")
    if sys.platform == "darwin":
        return _t("ollama.install.macos")
    # Linux
    pm = _detect_linux_pkg_manager()
    if pm == "pacman":
        return _t("ollama.install.arch")
    if pm:
        return _t("ollama.install.linux_known", pm=pm)
    return _t("ollama.install.linux_unknown")


def check_ollama(url: str = "http://localhost:11434") -> tuple[bool, str]:
    """
    综合检查 ollama 状态（i18n）。

    Returns:
        (ok, message)
    """
    from i18n import t as _t
    # 先看服务在不在跑（PATH 里没有 ollama 但服务在跑的情况，比如 daemon）
    if is_ollama_running(url):
        return True, _t("ollama.status.running")

    # 服务没起，再看命令有没有
    if is_ollama_installed():
        return False, _t("ollama.status.installed_not_running")

    # 都没有
    return False, _t("ollama.status.not_detected", hint=_ollama_install_hint())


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

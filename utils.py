"""
utils 模块 — 通用工具。

- ollama 服务探针（assert 用）
"""

from __future__ import annotations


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

"""
VectorStore 模块 — 共享的 Chroma 向量库管理器。

同一个目录下可以开多个 collection（相当于 SQLite 多个表）。
LibMemory 用 'package_index'，Memory.script 用 'script_index'。
"""

from __future__ import annotations

import logging
from pathlib import Path

# langchain_chroma / langchain_ollama 首次 import 约 3.6s — 挪到
# __init__ / get_collection 里 lazy import，让 import Memory.vector_store
# 几乎瞬时。VectorStore 实例化时再付 import 成本（一般发生在 on_mount
# 预热线程 / 首次搜索 / seed）。

logger = logging.getLogger(__name__)

# Ollama 不可用 / 想要的 model 没 pull 时自动 fallback 的清单（按顺序）
_EMBED_FALLBACKS = ("nomic-embed-text", "all-minilm", "mxbai-embed-large")

# 模块级缓存：避免每次启动都打 4 次 ollama API（~1-2s）
_OLLAMA_MODELS_CACHE: list[str] | None = None
_OLLAMA_MODELS_TS: float = 0.0
_OLLAMA_TTL = 30.0  # 秒


def _ollama_list_models() -> list[str] | None:
    """返回 ollama 已安装的 model 名（去 tag），失败返回 None。30s TTL 缓存。"""
    global _OLLAMA_MODELS_CACHE, _OLLAMA_MODELS_TS
    import time as _t
    now = _t.monotonic()
    if _OLLAMA_MODELS_CACHE is not None and now - _OLLAMA_MODELS_TS < _OLLAMA_TTL:
        return _OLLAMA_MODELS_CACHE
    try:
        import urllib.request
        import json
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=2) as r:
            data = json.loads(r.read().decode("utf-8"))
        names = [m.get("name", "").split(":")[0] for m in data.get("models", [])]
        _OLLAMA_MODELS_CACHE = names
        _OLLAMA_MODELS_TS = now
        return names
    except Exception:
        return None  # ollama 没起 / 网络断


def _ollama_has_model(name: str) -> bool:
    """检查 ollama 本地是否有指定 model。ollama 不可用时返回 True（让 OllamaEmbeddings 自己抛）。"""
    models = _ollama_list_models()
    if models is None:
        return True
    return name.split(":")[0] in models


def _resolve_embed_model(requested: str) -> str:
    """如果 requested 模型在 ollama 找不到，按 _EMBED_FALLBACKS 顺序找一个能用的。

    只调一次 ollama /api/tags，循环里复用结果。
    """
    if _ollama_has_model(requested):
        return requested
    logger.warning("配置的 embed model %r 在 ollama 找不到，尝试 fallback", requested)
    models = _ollama_list_models() or []
    for fb in _EMBED_FALLBACKS:
        if fb.split(":")[0] in models:
            logger.warning("  → 自动改用 %r（如要真正用 %r 请 ollama pull %s）", fb, requested, requested)
            return fb
    return requested


class VectorStore:
    """共享的 Chroma 向量库管理器。"""

    def __init__(
        self,
        persist_dir: Path | None = None,
        model: str | None = None,
    ):
        from langchain_ollama import OllamaEmbeddings

        from Memory.settings import get_config, get_paths

        self.persist_dir: Path = persist_dir or get_paths().lib_dir
        self.persist_dir.mkdir(parents=True, exist_ok=True)

        requested = model or get_config().embed_model
        resolved = _resolve_embed_model(requested)
        self.embed_model_name = resolved
        self.embed_model = OllamaEmbeddings(model=resolved)

    def get_collection(self, name: str) -> Chroma:
        """获取（或创建）一个 collection。"""
        from langchain_chroma import Chroma

        return Chroma(
            collection_name=name,
            embedding_function=self.embed_model,
            persist_directory=str(self.persist_dir),
        )


# 全局单例
_vector_store: VectorStore | None = None


def get_vector_store() -> VectorStore:
    """获取共享的 VectorStore 单例。"""
    global _vector_store
    if _vector_store is None:
        _vector_store = VectorStore()
    return _vector_store

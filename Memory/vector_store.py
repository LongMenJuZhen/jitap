"""
VectorStore 模块 — 共享的 Chroma 向量库管理器。

同一个目录下可以开多个 collection（相当于 SQLite 多个表）。
LibMemory 用 'package_index'，Memory.script 用 'script_index'。
"""

from __future__ import annotations

import logging
from pathlib import Path

from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings

logger = logging.getLogger(__name__)

# Ollama 不可用 / 想要的 model 没 pull 时自动 fallback 的清单（按顺序）
_EMBED_FALLBACKS = ("nomic-embed-text", "all-minilm", "mxbai-embed-large")


def _ollama_has_model(name: str) -> bool:
    """检查 ollama 本地是否有指定 model。"""
    try:
        import urllib.request
        import json
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=2) as r:
            data = json.loads(r.read().decode("utf-8"))
        models = {m.get("name", "").split(":")[0] for m in data.get("models", [])}
        return name.split(":")[0] in models
    except Exception:
        # ollama 没起 → 探测不到也算有（让 OllamaEmbeddings 自己抛更明确的错）
        return True


def _resolve_embed_model(requested: str) -> str:
    """如果 requested 模型在 ollama 找不到，按 _EMBED_FALLBACKS 顺序找一个能用的。"""
    if _ollama_has_model(requested):
        return requested
    logger.warning("配置的 embed model %r 在 ollama 找不到，尝试 fallback", requested)
    for fb in _EMBED_FALLBACKS:
        if _ollama_has_model(fb):
            logger.warning("  → 自动改用 %r（如要真正用 %r 请 `ollama pull %s`）", fb, requested, requested)
            return fb
    # 一个 fallback 都没有：原样返回让 OllamaEmbeddings 抛错
    return requested


class VectorStore:
    """共享的 Chroma 向量库管理器。"""

    def __init__(
        self,
        persist_dir: Path | None = None,
        model: str | None = None,
    ):
        from Memory.settings import get_config, get_paths

        self.persist_dir: Path = persist_dir or get_paths().lib_dir
        self.persist_dir.mkdir(parents=True, exist_ok=True)

        requested = model or get_config().embed_model
        resolved = _resolve_embed_model(requested)
        self.embed_model_name = resolved
        self.embed_model = OllamaEmbeddings(model=resolved)

    def get_collection(self, name: str) -> Chroma:
        """获取（或创建）一个 collection。"""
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

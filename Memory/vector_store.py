"""
VectorStore 模块 — 共享的 Chroma 向量库管理器。

同一个目录下可以开多个 collection（相当于 SQLite 多个表）。
LibMemory 用 'package_index'，ScriptVDB 用 'script_index'。
"""

from __future__ import annotations

from pathlib import Path

from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings


class VectorStore:
    """共享的 Chroma 向量库管理器。"""

    def __init__(
        self,
        persist_dir: Path | None = None,
        model: str | None = None,
    ):
        from Memory.settings import get_settings
        settings = get_settings()

        self.persist_dir: Path = persist_dir or settings.lib_dir
        self.persist_dir.mkdir(parents=True, exist_ok=True)

        self.embed_model = OllamaEmbeddings(
            model=model or settings.embed_model
        )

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

"""
VectorStore 模块 — 共享的 Chroma 向量库管理器。

同一个目录下可以开多个 collection（相当于 SQLite 多个表）。
LibMemory 用 'package_index'，Memory.script 用 'script_index'。
"""

from __future__ import annotations

import json
import logging
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING

# langchain_chroma / langchain_ollama 首次 import 约 3.6s — 挪到
# __init__ / get_collection 里 lazy import，让 import Memory.vector_store
# 几乎瞬时。VectorStore 实例化时再付 import 成本（一般发生在 on_mount
# 预热线程 / 首次搜索 / seed）。

if TYPE_CHECKING:
    # 仅给静态分析器/IDE 看的类型，运行时仍走 get_collection 内的 lazy import。pycharm看来对lazy import还不友好，先这么hack着
    from langchain_chroma import Chroma

logger = logging.getLogger(__name__)

_OLLAMA_BASE = "http://localhost:11434"


def _ollama_api(path: str, *, timeout: float = 2.0) -> dict | None:
    """GET ollama REST API，失败（服务未起 / 超时 / 网络）返回 None。"""
    try:
        with urllib.request.urlopen(f"{_OLLAMA_BASE}{path}", timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return None


class VectorStore:
    """共享的 Chroma 向量库管理器。

    构造时一次性 assert：ollama 服务在跑 + embed model 已 pull。
    失败抛 AssertionError（i18n），让用户在首次搜索/seed 时看到清晰错误。
    """

    def __init__(
        self,
        persist_dir: Path | None = None,
        model: str | None = None,
    ):
        from langchain_ollama import OllamaEmbeddings

        from jitap.Memory.settings import get_config, get_paths

        self.persist_dir: Path = persist_dir or get_paths().lib_dir
        self.persist_dir.mkdir(parents=True, exist_ok=True)

        self.embed_model_name: str = model or get_config().embed_model
        self.embed_model = OllamaEmbeddings(model=self.embed_model_name)

        from jitap.i18n import t as _t
        assert _ollama_api("/api/version") is not None, _t(
            "vector.ollama.down", model=self.embed_model_name
        )
        tags = _ollama_api("/api/tags") or {}
        names = {m.get("name", "").split(":")[0] for m in tags.get("models", [])}
        assert self.embed_model_name.split(":")[0] in names, _t(
            "vector.ollama.model_missing", model=self.embed_model_name
        )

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

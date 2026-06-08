"""
VectorStore 模块 — 共享的 Chroma 向量库管理器。

同一个目录下可以开多个 collection（相当于 SQLite 多个表）。
LibMemory 用 'package_index'，Memory.script 用 'script_index'。
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

# langchain_chroma / langchain_ollama 首次 import 约 3.6s — 挪到
# __init__ / get_collection 里 lazy import，让 import Memory.vector_store
# 几乎瞬时。VectorStore 实例化时再付 import 成本（一般发生在 on_mount
# 预热线程 / 首次搜索 / seed）。

if TYPE_CHECKING:
    # 仅给静态分析器/IDE 看的类型，运行时仍走 get_collection 内的 lazy import。
    from langchain_chroma import Chroma

logger = logging.getLogger(__name__)


class VectorStore:
    """共享的 Chroma 向量库管理器。

    构造时一次性 assert：ollama 服务在跑 + embed model 已 pull。
    失败抛 RuntimeError（i18n），让用户在首次搜索/seed 时看到清晰错误，
    而不是埋一个静默 fallback。
    """

    def __init__(
        self,
        persist_dir: Path | None = None,
        model: str | None = None,
    ):
        from langchain_ollama import OllamaEmbeddings

        from Memory.settings import get_config, get_paths
        from utils import is_ollama_running

        self.persist_dir: Path = persist_dir or get_paths().lib_dir
        self.persist_dir.mkdir(parents=True, exist_ok=True)

        self.embed_model_name: str = model or get_config().embed_model
        self.embed_model = OllamaEmbeddings(model=self.embed_model_name)

        # 一次性 assert：服务在 + model 也在。不可用就抛清晰错误。
        # 用 import 内部的 i18n 避免循环（i18n 不 import Memory.*）。
        from i18n import t as _t
        assert is_ollama_running(), _t(
            "vector.ollama.down", model=self.embed_model_name
        )
        assert self._ollama_has_model(self.embed_model_name), _t(
            "vector.ollama.model_missing", model=self.embed_model_name
        )

    @staticmethod
    def _ollama_has_model(name: str) -> bool:
        """检查 ollama 本地是否有指定 model。不可用时返回 False（让上层抛错）。"""
        import json
        import urllib.request
        try:
            with urllib.request.urlopen(
                "http://localhost:11434/api/tags", timeout=2
            ) as r:
                data = json.loads(r.read().decode("utf-8"))
        except Exception:
            return False
        names = {m.get("name", "").split(":")[0] for m in data.get("models", [])}
        return name.split(":")[0] in names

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

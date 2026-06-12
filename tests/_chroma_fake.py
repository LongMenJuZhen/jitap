"""
共享测试 fake：内存版 Chroma + 短路 VectorStore。

抽到这里是为了让任何测试文件能直接 import 而不需要通过 conftest 拿到 fixture。

用法：
    from tests._chroma_fake import patch_vector_store

    def test_x(monkeypatch):
        patch_vector_store(monkeypatch)
        # Memory.script / Memory.lib 现在走纯内存，不打 ollama
"""

from __future__ import annotations

from typing import Any


class FakeChroma:
    """内存版 chroma：add_documents 真存、get 真读、similarity 永远空。

    VectorStore.get_collection 用这个替身后，整个 Memory.script / Memory.lib 链路
    就不再打 ollama 嵌入了。给需要「业务逻辑」但不需要「embed 真实命中」
    的测试省 10+ 秒/个。
    """

    def __init__(self) -> None:
        self._docs: dict = {}  # id -> (page_content, metadata)

    def get(self, ids: list[str] | None = None, include: list[str] | None = None, **kw: Any) -> dict:
        if ids is None:
            sel = list(self._docs.items())
        else:
            sel = [(i, self._docs[i]) for i in ids if i in self._docs]
        return {
            "ids": [i for i, _ in sel],
            "documents": [d[0] for _, d in sel],
            "metadatas": [d[1] for _, d in sel],
        }

    def delete(self, ids: list[str] | None = None, **kw: Any) -> None:
        for i in ids or []:
            self._docs.pop(i, None)

    def add_documents(self, docs: list, ids: list[str] | None = None, **kw: Any) -> None:
        for i, d in zip(ids or [], docs or []):
            self._docs[i] = (getattr(d, "page_content", ""), getattr(d, "metadata", {}) or {})

    def similarity_search(self, *a: Any, **kw: Any) -> list:
        return []

    def similarity_search_with_score(self, *a: Any, **kw: Any) -> list:
        return []


class _DummyEmbeddings:
    """空 embedder：不真打 ollama，只占位让 langchain 不报错。"""

    def __init__(self, *a: Any, **kw: Any) -> None:
        self.model = kw.get("model") or (a[0] if a else "")

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[0.0] * 4 for _ in texts]

    def embed_query(self, text: str) -> list[float]:
        return [0.0] * 4


# 每个 name 一个 fake 实例（save/clear/get_all 共享数据）。
# monkeypatch 会自动重置，但 collections 字典在 module 级别。
_collections: dict[str, FakeChroma] = {}


def _make_fake_vector_store():
    """返回一个 _FakeVectorStore 类，构造时不打 ollama，get_collection 返回 FakeChroma。"""
    class _FakeVectorStore:
        def __init__(self, persist_dir=None, model=None):
            from jitap.Memory.settings import get_config, get_paths
            self.persist_dir = persist_dir or get_paths().lib_dir
            self.persist_dir.mkdir(parents=True, exist_ok=True)
            self.embed_model_name = model or get_config().embed_model
            self.embed_model = _DummyEmbeddings(model=self.embed_model_name)

        def get_collection(self, name: str) -> FakeChroma:
            if name not in _collections:
                _collections[name] = FakeChroma()
            return _collections[name]

    return _FakeVectorStore


def patch_vector_store(monkeypatch) -> FakeChroma:
    """把 Memory.vector_store.VectorStore 整个短路为内存版本。返回 FakeChroma 类型
    供需要构造特定 fixture 的测试用（普通测试直接用 pytest 的 fake_chroma fixture）。
    """
    from jitap.Memory.vector_store import VectorStore
    FakeVS = _make_fake_vector_store()
    monkeypatch.setattr(VectorStore, "__init__", FakeVS.__init__)
    monkeypatch.setattr(VectorStore, "get_collection", FakeVS.get_collection)
    return FakeChroma

"""
测试公共 fixture。

每个测试都用临时目录跑 VectorStore / LibMemory / ScriptStore，
避免污染用户真实数据。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

# 让根目录的 jitap 包可导入
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("PYTHONPATH", str(ROOT))

TEST_EMBED_MODEL = os.environ.get("JITAP_TEST_EMBED_MODEL", "nomic-embed-text")


@pytest.fixture(autouse=True)
def _isolate_settings(monkeypatch, tmp_path):
    """全局自动 fixture：每个测试都用临时目录 + 测试专用 embed 模型。

    通过 monkeypatch `Memory.settings.get_paths` 隔离——平台路径是
    platformdirs 管的（XDG_DATA_HOME 等），jitap 不发明 env 覆盖；
    测试只走 patch。
    """
    data_dir = tmp_path / "jitap_data"
    config_dir = tmp_path / "jitap_config"
    data_dir.mkdir(parents=True, exist_ok=True)
    config_dir.mkdir(parents=True, exist_ok=True)

    from Memory import settings as settings_mod
    monkeypatch.setattr(
        settings_mod,
        "get_paths",
        lambda: settings_mod.Paths(config_dir=config_dir, data_dir=data_dir, lib_dir=data_dir / "lib"),
    )
    monkeypatch.setenv("JITAP_EMBED_MODEL", TEST_EMBED_MODEL)

    # 重置单例 + i18n 回到 zh（避免 /lang en 测试漏出来影响后续中文断言）
    import Memory.vector_store as vs_mod
    import i18n
    settings_mod._cfg = None
    vs_mod._vector_store = None
    i18n.set_lang("zh")

    yield data_dir

    settings_mod._cfg = None
    vs_mod._vector_store = None
    i18n.set_lang("zh")


@pytest.fixture
def tmp_data_dir(_isolate_settings):
    return _isolate_settings


class _FakeChroma:
    """内存版 chroma：add_documents 真存、get 真读、similarity 永远空。

    VectorStore.get_collection 用这个替身后，整个 Memory.script / Memory.lib 链路
    就不再打 ollama 嵌入了。给需要「业务逻辑」但不需要「embed 真实命中」
    的测试省 10+ 秒/个。
    """

    def __init__(self):
        self._docs: dict = {}  # id -> (page_content, metadata)

    def get(self, ids=None, include=None, **kw):
        if ids is None:
            sel = list(self._docs.items())
        else:
            sel = [(i, self._docs[i]) for i in ids if i in self._docs]
        return {
            "ids": [i for i, _ in sel],
            "documents": [d[0] for _, d in sel],
            "metadatas": [d[1] for _, d in sel],
        }

    def delete(self, ids=None, **kw):
        for i in ids or []:
            self._docs.pop(i, None)

    def add_documents(self, docs, ids=None, **kw):
        for i, d in zip(ids or [], docs or []):
            self._docs[i] = (getattr(d, "page_content", ""), getattr(d, "metadata", {}) or {})

    def similarity_search(self, *a, **kw):
        return []

    def similarity_search_with_score(self, *a, **kw):
        return []


@pytest.fixture
def fake_chroma(monkeypatch):
    """把 VectorStore 整个短路：跳过 ollama HTTP 探针和真实 embed。

    VectorStore.__init__ 里有两个会打 ollama 的点：
    1. OllamaEmbeddings(model=...) 实例化
    2. self._ollama_has_model() 探 /api/tags
    + get_collection 走真 chroma 持久化。
    全部 patch 掉，整个 vector store 链路纯内存。
    """
    from Memory.vector_store import VectorStore
    from langchain_ollama import OllamaEmbeddings

    class _DummyEmbeddings:
        def __init__(self, *a, **kw):
            self.model = kw.get("model") or (a[0] if a else "")

        def embed_documents(self, texts):
            return [[0.0] * 4 for _ in texts]

        def embed_query(self, text):
            return [0.0] * 4

    # 完全替换 VectorStore 构造和 get_collection 工厂
    # 注意：get_collection 必须缓存每个 name 对应的实例，否则
    # save()/clear()/get_all() 各自拿到一个空 _FakeChroma，数据互相看不见。
    _collections: dict = {}

    class _FakeVectorStore:
        def __init__(self, persist_dir=None, model=None):
            from Memory.settings import get_config, get_paths
            self.persist_dir = persist_dir or get_paths().lib_dir
            self.persist_dir.mkdir(parents=True, exist_ok=True)
            self.embed_model_name = model or get_config().embed_model
            self.embed_model = _DummyEmbeddings(model=self.embed_model_name)

        def get_collection(self, name):
            if name not in _collections:
                _collections[name] = _FakeChroma()
            return _collections[name]

    # 每次测试 fixture 重置 + monkeypatch 会自动恢复
    monkeypatch.setattr(VectorStore, "__init__", _FakeVectorStore.__init__)
    monkeypatch.setattr(VectorStore, "get_collection", _FakeVectorStore.get_collection)
    return _FakeChroma

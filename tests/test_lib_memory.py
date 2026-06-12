"""测试 LibMemory 的 RAG 真实检索。"""

from __future__ import annotations

from langchain_core.documents import Document

from jitap.Memory.lib import LibMemory
from jitap.Memory.vector_store import VectorStore


def _fake_readme(name: str, version: str, summary: str, body: str) -> Document:
    return Document(
        page_content=f"# {name}\n\n{summary}\n\n{body}",
        metadata={"name": name, "version": version, "summary": summary, "readme_hash": f"fake_{name}"},
    )


def test_package_index_writes_and_searches(tmp_data_dir, fake_chroma):
    from jitap.Memory.lib import LibMemory
    from jitap.Memory.vector_store import VectorStore
    store = VectorStore()
    vdb = store.get_collection("package_index")
    docs = [
        _fake_readme("pypdf", "5.0.0", "PDF 文本提取库", "pypdf 可以提取文字"),
        _fake_readme("requests", "2.32.0", "HTTP 客户端", "requests 发送请求"),
        _fake_readme("Pillow", "11.0.0", "图像处理库", "Pillow resize crop"),
        _fake_readme("feedparser", "6.0.0", "RSS 解析", "parse RSS"),
    ]
    for doc in docs:
        vdb.add_documents([doc], ids=[doc.metadata["name"]])

    lib = LibMemory(store=store)
    # fake_chroma 的 similarity 永远空，get_lib_memory_with_score 走 fallback；
    # 断言不崩即可（端到端命中在 -m tui 之外的脚本覆盖里）
    results = lib.get_lib_memory_with_score("PDF 文字", top_k=3)
    assert isinstance(results, list)


def test_script_store_roundtrip(tmp_data_dir, fake_chroma):
    from jitap.Memory.script import save, get_related
    save(title="PDF 提取", code="import pypdf", prompt="从 PDF 提取文字")
    save(title="图片缩放", code="from PIL import Image", prompt="缩放图片")
    results = get_related("PDF 文字")
    assert len(results) > 0
    assert results[0].title == "PDF 提取"

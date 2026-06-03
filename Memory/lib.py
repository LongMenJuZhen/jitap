"""
LibMemory 模块 — PyPI 包 README 的向量记忆库。

用 Chroma + OllamaEmbeddings 做语义检索。
LibMemory 和 ScriptVDB 共享同一个 VectorStore（同一目录不同 collection）。
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from urllib.request import Request, urlopen

from docling.datamodel.base_models import InputFormat
from docling.document_converter import DocumentConverter
from langchain_core.documents import Document
from Memory.vector_store import VectorStore, get_vector_store


# ======================== PyPI 工具函数 ========================

def _fetch_pypi_json(package_name: str) -> dict | None:
    """从 PyPI JSON API 获取包的元数据。"""
    url = f"https://pypi.org/pypi/{package_name}/json"
    req = Request(
        url,
        headers={"User-Agent": "jita/0.1.0 (+https://github.com/LongMenJuZhen/jita)"},
    )
    try:
        with urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"[!] 获取 {package_name} 的 PyPI 数据失败: {e}")
        return None


def _extract_readme(info: dict) -> str | None:
    """从 PyPI info 中提取 README 内容（HTML -> Markdown via docling）。"""
    description = info.get("description", "")
    summary = info.get("summary", "")

    if description and len(description.strip()) > 50:
        try:
            result = DocumentConverter().convert_string(
                description,
                format=InputFormat.HTML,
                name=f"{info.get('name', 'unknown')}.html",
            )
            markdown = result.document.export_to_markdown()
            if markdown and len(markdown.strip()) > 10:
                return markdown.strip()
        except Exception as e:
            print(f"[!] docling HTML->MD 转换失败，fallback 到纯文本: {e}")
        # fallback: 去掉 HTML 标签
        text = re.sub(r"<[^>]+>", "", description)
        return text.strip()

    if summary:
        return summary.strip()

    return None


def _package_readme_hash(readme: str) -> str:
    """计算 README 的 hash，用于判断是否需要更新。"""
    return hashlib.sha256(readme.encode("utf-8")).hexdigest()[:16]


# ======================== LibMemory ========================

class LibMemory:
    """
    基于 PyPI README 的向量记忆库，用来向 LLM 推荐可以用的库。
    使用 VectorStore 中的 'package_index' collection。
    """

    def __init__(self, store: VectorStore | None = None):
        self._store = store or get_vector_store()
        self.vdb = self._store.get_collection("package_index")

    @property
    def prefer_packages(self) -> set[str]:
        from Memory.settings import get_settings
        pkgs = get_settings().prefer_packages
        return pkgs if isinstance(pkgs, set) else set()

    def _list_db_packages(self) -> set[str]:
        """获取 Chroma 中已有的所有包名（ids）。"""
        all_ids = self.vdb.get(include=["metadatas"])["ids"]
        return set(all_ids)

    def update_lib_memory(self) -> None:
        """同步 PyPI 包列表到 Chroma 向量库。"""
        config_pkgs = self.prefer_packages
        db_pkgs = self._list_db_packages()

        # 删除配置里没有的包
        to_delete = db_pkgs - config_pkgs
        if to_delete:
            print(f"[*] 删除不再关注的包: {to_delete}")
            self.vdb.delete(ids=list(to_delete))

        # 处理每个配置的包
        for pkg in config_pkgs:
            print(f"[*] 处理包: {pkg}")
            data = _fetch_pypi_json(pkg)
            if not data:
                continue

            info = data.get("info", {})
            version = info.get("version", "")
            readme = _extract_readme(info)

            if not readme:
                print(f"[!] {pkg}: 未找到 README，跳过")
                continue

            current_hash = _package_readme_hash(readme)

            # 检查是否需要更新
            existing = self.vdb.get(ids=[pkg], include=["metadatas"])
            if existing["ids"]:
                meta = existing["metadatas"][0] or {}
                old_version = meta.get("version", "")
                old_hash = meta.get("readme_hash", "")
                if version == old_version and current_hash == old_hash:
                    print(f"[*] {pkg}: 版本和 README 未变更，跳过")
                    continue
                print(f"[*] {pkg}: 检测到更新 (v{old_version} -> v{version})")
                self.vdb.delete(ids=[pkg])

            # 构建 Document 并写入
            doc = Document(
                page_content=readme,
                metadata={
                    "name": pkg,
                    "version": version,
                    "home_page": info.get("home_page", ""),
                    "project_urls": json.dumps(info.get("project_urls") or {}),
                    "author": info.get("author", ""),
                    "license": info.get("license", ""),
                    "summary": info.get("summary", ""),
                    "readme_hash": current_hash,
                },
            )
            self.vdb.add_documents([doc], ids=[pkg])
            action = "更新" if existing["ids"] else "新增"
            print(f"[+] {pkg}: {action}完成 (v{version})")

    def get_lib_memory(self, query: str, top_k: int = 5) -> list[Document]:
        """根据用户查询做语义匹配，返回最相关的包 README 文档。"""
        return self.vdb.similarity_search(query, k=top_k)

    def get_lib_memory_with_score(
        self, query: str, top_k: int = 5
    ) -> list[tuple[Document, float]]:
        """带相似度分数的语义检索。"""
        return self.vdb.similarity_search_with_score(query, k=top_k)


# ======================== ScriptVDB ========================

class ScriptVDB:
    """
    脚本历史的向量索引。

    使用 VectorStore 中的 'script_index' collection，
    配合 ScriptHistory 做"语义相似度 + 使用次数"的混合排序。
    """

    def __init__(self, store: VectorStore | None = None):
        self._store = store or get_vector_store()
        self.vdb = self._store.get_collection("script_index")

    def upsert(self, script_id: str, text: str, metadata: dict) -> None:
        """插入或更新一条脚本索引。"""
        # 删除旧记录（如果存在），防止 chroma id 冲突
        existing = self.vdb.get(ids=[script_id])
        if existing["ids"]:
            self.vdb.delete(ids=[script_id])

        doc = Document(page_content=text, metadata=metadata)
        self.vdb.add_documents([doc], ids=[script_id])

    def delete(self, script_id: str) -> None:
        """删除一条索引。"""
        self.vdb.delete(ids=[script_id])

    def search(self, query: str, top_k: int = 10) -> list[tuple[str, float]]:
        """
        语义检索脚本，返回 (script_id, score) 列表。
        score 越低越相似（Chroma 距离）。
        """
        results = self.vdb.similarity_search_with_score(query, k=top_k)
        return [
            (doc.metadata.get("script_id", ""), float(score))
            for doc, score in results
        ]

    def clear(self) -> None:
        """清空所有索引。"""
        all_ids = self.vdb.get()["ids"]
        if all_ids:
            self.vdb.delete(ids=all_ids)

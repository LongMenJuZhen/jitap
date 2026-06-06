"""
脚本历史管理。

设计：Chroma 向量库是**唯一真相**。所有脚本数据
（title / code / prompt / use_count / created_at）都存在 Chroma 的
metadata + page_content 里，Chroma 自己管持久化（lib_dir）。

API 是纯函数式：每个函数内部自己拿 collection，不用类。
"""

from __future__ import annotations

import logging
import math
import uuid
from dataclasses import dataclass
from datetime import datetime

from langchain_core.documents import Document
from Memory.vector_store import get_vector_store

logger = logging.getLogger(__name__)

SIMILARITY_WEIGHT = 0.7
USE_COUNT_WEIGHT = 0.3
_SCRIPT_INDEX = "script_index"


@dataclass(frozen=True)
class Script:
    """脚本快照——从 Chroma 读出来的值对象。"""
    script_id: str
    title: str
    code: str
    prompt: str = ""
    use_count: int = 0
    created_at: str = ""


def _collection():
    """获取脚本 collection。"""
    return get_vector_store().get_collection(_SCRIPT_INDEX)


def _record_to_script(record: dict) -> Script:
    """Chroma 记录 → Script 值对象。"""
    meta = record["metadata"]
    return Script(
        script_id=record["id"],
        title=meta.get("title", record["id"]),
        code=meta.get("code", ""),
        prompt=meta.get("prompt", ""),
        use_count=int(meta.get("use_count", 0)),
        created_at=meta.get("created_at", ""),
    )


def _index_text(script: Script) -> str:
    """检索用的拼接文本（不含 code，避免重复 + 节约 token）。"""
    return f"{script.title}\n{script.prompt}"


# ======================== 读 ========================

def get(script_id: str) -> Script | None:
    """按 id 获取单条脚本。"""
    vdb = _collection()
    result = vdb.get(ids=[script_id], include=["documents", "metadatas"])
    if not result["ids"]:
        return None
    return _record_to_script({
        "id": script_id,
        "text": result["documents"][0],
        "metadata": result["metadatas"][0] or {},
    })


def get_all() -> list[Script]:
    """返回所有脚本，按 use_count 倒序。"""
    vdb = _collection()
    result = vdb.get(include=["documents", "metadatas"])
    scripts = [
        _record_to_script({"id": sid, "text": doc, "metadata": meta or {}})
        for sid, doc, meta in zip(
            result["ids"], result["documents"], result["metadatas"]
        )
    ]
    scripts.sort(key=lambda s: s.use_count, reverse=True)
    return scripts


def get_related(query: str) -> list[Script]:
    """
    根据用户 prompt 检索相关脚本。

    排序策略：
    - 空查询：按 use_count 倒序
    - 有查询：语义相似度 × 0.7 + log(使用次数+1) × 0.3
    """
    if not query.strip():
        return get_all()

    vdb = _collection()
    try:
        results = vdb.similarity_search_with_score(query, k=20)
    except Exception as e:
        logger.warning("向量检索失败: %s", e)
        return get_all()

    if not results:
        return get_all()

    # 距离 → 相似度（1/(1+dist) 归一化到 0~1）
    sims = {
        doc.metadata.get("script_id", ""): 1.0 / (1.0 + float(score))
        for doc, score in results
    }

    scored: list[tuple[float, Script]] = []
    for script in get_all():
        sim = sims.get(script.script_id, 0.0)
        final = sim * SIMILARITY_WEIGHT + math.log(script.use_count + 1) * USE_COUNT_WEIGHT
        if final > 0:
            scored.append((final, script))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [s for _, s in scored]


# ======================== 写 ========================

def save(title: str, code: str, prompt: str = "") -> Script:
    """保存一个新脚本，返回 Script 对象。"""
    script = Script(
        script_id=uuid.uuid4().hex,
        title=title,
        code=code,
        prompt=prompt,
        created_at=datetime.now().isoformat(),
    )
    vdb = _collection()
    try:
        vdb.delete(ids=[script.script_id])
    except Exception:
        pass
    vdb.add_documents(
        [Document(page_content=_index_text(script), metadata={
            "script_id": script.script_id,
            "title": script.title,
            "code": script.code,
            "prompt": script.prompt,
            "use_count": script.use_count,
            "created_at": script.created_at,
        })],
        ids=[script.script_id],
    )
    return script


def remove(script_id: str) -> bool:
    """删除指定脚本。"""
    try:
        _collection().delete(ids=[script_id])
        return True
    except Exception as e:
        logger.warning("删除失败: %s", e)
        return False


def clear() -> None:
    """清空所有脚本索引（测试/重置用）。"""
    vdb = _collection()
    all_ids = vdb.get()["ids"]
    if all_ids:
        vdb.delete(ids=all_ids)


# ======================== 改 metadata（不重嵌入） ========================

def _patch_metadata(script_id: str, patch: dict) -> bool:
    """Chroma 没有原生 patch，实现是 get → 改 → upsert 同文本。"""
    vdb = _collection()
    existing = vdb.get(ids=[script_id], include=["documents", "metadatas"])
    if not existing["ids"]:
        return False
    doc = existing["documents"][0]
    meta = existing["metadatas"][0] or {}
    meta.update(patch)
    vdb.delete(ids=[script_id])
    vdb.add_documents(
        [Document(page_content=doc, metadata=meta)],
        ids=[script_id],
    )
    return True


def increment_use(script_id: str) -> None:
    """将指定脚本的 use_count +1。只改 metadata，不重嵌入。"""
    s = get(script_id)
    if s is None:
        return
    try:
        _patch_metadata(script_id, {"use_count": s.use_count + 1})
    except Exception as e:
        logger.warning("更新 use_count 失败: %s", e)


def update_code(script_id: str, new_code: str) -> bool:
    """更新脚本代码（用户编辑后回写）。"""
    try:
        return _patch_metadata(script_id, {"code": new_code})
    except Exception as e:
        logger.warning("更新代码失败: %s", e)
        return False

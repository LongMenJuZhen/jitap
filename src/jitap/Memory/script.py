"""
脚本历史管理。

设计：Chroma 向量库是**唯一真相**。所有脚本数据
（title / code / prompt / use_count / created_at / hotkey /
favorited / last_used_at）都存在 Chroma 的 metadata 里，
外加一份"相似度检索用的描述文本"（_script_doc 拼接）。
Chroma 自己管持久化（lib_dir）。

API 是纯函数式：每个函数内部自己拿 collection，不用类。

本文件结构（按函数功能）：

    内部 helper   _script_doc / _collection / _record_to_script
                 / _meta_from_script / _patch_metadata / _match_by_title
    读            get / get_all / get_recent / get_stats / get_favorites
                 / get_by_hotkey / get_hotkey_candidates / get_top
                 / find_by_title / get_related
    写            save / remove / clear
    元数据改     increment_use / update_code
    快捷键/收藏  propose_hotkey / set_hotkey / toggle_favorite
    首次启动     seed_if_empty / is_seeded / last_seed_error
"""

from __future__ import annotations

import logging
import math
import re
import uuid
from dataclasses import dataclass
from datetime import datetime

from langchain_core.documents import Document
from jitap.Memory.vector_store import get_vector_store

logger = logging.getLogger(__name__)

SIMILARITY_WEIGHT = 0.7
USE_COUNT_WEIGHT = 0.3
HOTKEY_BONUS = 1.0  # 精确命中 hotkey 时再加的额外分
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
    hotkey: str = ""
    favorited: bool = False
    last_used_at: str = ""
    suggested_hotkey: str = ""  # AI 在生成脚本时提议的快捷键；空 = 无建议或老数据


def _script_doc(script: Script) -> Document:
    """包一层：调用方只关心"业务对象 + 描述文本"，不必接触 langchain 字段名。"""
    return Document(
        page_content=f"{script.title}\n{script.prompt}",
        metadata=_meta_from_script(script),
    )


def _collection():
    """获取脚本 collection。"""
    return get_vector_store().get_collection(_SCRIPT_INDEX)


def _record_to_script(record: dict) -> Script:
    """Chroma 记录 → Script 值对象。"""
    meta = record["metadata"] or {}
    sid = record["id"]
    # 反射式转换：按 Script 字段类型逐个 coerce。chroma metadata 都是字符串，
    # 但 Script 注解有 int/bool，需要还原。
    return Script(
        script_id=sid,
        title=meta.get("title", sid) or sid,
        code=meta.get("code", "") or "",
        prompt=meta.get("prompt", "") or "",
        use_count=int(meta.get("use_count") or 0),
        created_at=meta.get("created_at", "") or "",
        hotkey=meta.get("hotkey") or "",
        favorited=bool(meta.get("favorited")),
        last_used_at=meta.get("last_used_at") or "",
        suggested_hotkey=meta.get("suggested_hotkey") or "",
    )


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


def get_all(include_marker: bool = False) -> list[Script]:
    """返回所有脚本，按 (favorited, use_count) 倒序。

    Args:
        include_marker: 是否包含 seed marker（默认 False，浏览器/候选不应出现）
    """
    vdb = _collection()
    result = vdb.get(include=["documents", "metadatas"])
    scripts = []
    for sid, doc, meta in zip(result["ids"], result["documents"], result["metadatas"]):
        if not include_marker and sid == _SEEDED_FLAG:
            continue
        scripts.append(_record_to_script({"id": sid, "text": doc, "metadata": meta or {}}))
    scripts.sort(key=lambda s: (s.favorited, s.use_count), reverse=True)
    return scripts


def get_recent(limit: int = 10) -> list[Script]:
    """返回最近用过的脚本（按 last_used_at 倒序）。"""
    scripts = [s for s in get_all() if s.last_used_at]
    scripts.sort(key=lambda s: s.last_used_at, reverse=True)
    return scripts[:limit]


def get_stats() -> dict:
    """返回脚本库的统计信息。"""
    scripts = get_all()
    return {
        "total": len(scripts),
        "favorited": sum(1 for s in scripts if s.favorited),
        "with_hotkey": sum(1 for s in scripts if s.hotkey),
        "total_uses": sum(s.use_count for s in scripts),
        "top_used": sorted(scripts, key=lambda s: s.use_count, reverse=True)[:5],
    }


def get_favorites() -> list[Script]:
    """返回所有收藏的脚本。"""
    return [s for s in get_all() if s.favorited]


def get_by_hotkey(hotkey: str) -> Script | None:
    """按快捷键（大小写不敏感）获取脚本。"""
    if not hotkey:
        return None
    hk = hotkey.strip().lower()
    for s in get_all():
        if s.hotkey and s.hotkey.lower() == hk:
            return s
    return None


def get_hotkey_candidates(threshold: int = 3, limit: int = 9) -> list[Script]:
    """获取需要建议快捷键的脚本：use_count >= threshold 且没设过快捷键。

    按"是否有 AI 建议"排序：有 AI 建议的优先（语义最准），再用 use_count 排序。
    """
    candidates = [
        s for s in get_all()
        if s.use_count >= threshold and not s.hotkey
    ]
    candidates.sort(
        key=lambda s: (not bool(s.suggested_hotkey), -s.use_count)
    )
    return candidates[:limit]


def get_suggested_hotkey_pending(threshold: int = 3, limit: int = 9) -> list[Script]:
    """只返回"AI 给了建议但用户尚未注册"的脚本——prompt 阈值弹窗用。"""
    candidates = [
        s for s in get_all()
        if s.use_count >= threshold and not s.hotkey and s.suggested_hotkey
    ]
    candidates.sort(key=lambda s: -s.use_count)
    return candidates[:limit]


def get_top(limit: int = 10) -> list[Script]:
    """返回 use_count 最高的脚本（>0 的优先；=0 的按 created_at 倒序补齐）。"""
    scripts = get_all()
    used = [s for s in scripts if s.use_count > 0]
    unused = [s for s in scripts if s.use_count == 0]
    used.sort(key=lambda s: s.use_count, reverse=True)
    unused.sort(key=lambda s: s.created_at, reverse=True)
    return (used + unused)[:limit]


def _match_by_title(prefix: str) -> list[Script]:
    """按 title 前缀（大小写不敏感）匹配脚本。空 prefix 返回 []。"""
    p = (prefix or "").strip().lower()
    if not p:
        return []
    return [s for s in get_all() if s.title.lower().startswith(p)]


def find_by_title(prefix: str, limit: int = 5) -> list[Script]:
    """按标题前缀模糊匹配（大小写不敏感），返回前 N 个；收藏 + use_count 高的排前。"""
    matches = _match_by_title(prefix)
    matches.sort(key=lambda s: (s.favorited, s.use_count), reverse=True)
    return matches[:limit]


def delete_by_title(prefix: str) -> list[Script]:
    """按标题前缀删除（匹配多个就全删）。返回被删的脚本列表。"""
    targets = _match_by_title(prefix)
    for s in targets:
        remove(s.script_id)
    return targets


def get_related(query: str) -> list[Script]:
    """
    根据用户 prompt 检索相关脚本。

    排序策略：
    - 空查询：按 (favorited, use_count) 倒序
    - 有查询：
        * 精确命中 hotkey 的脚本直接置顶（额外分 +HOTKEY_BONUS）
        * 其余按 语义相似度 × 0.7 + log(使用次数+1) × 0.3
    """
    if not query.strip():
        return get_all()

    q = query.strip()

    # 1) 精确 hotkey 命中：直接放在最前
    all_scripts = get_all()
    exact = next((s for s in all_scripts if s.hotkey and s.hotkey.lower() == q.lower()), None)

    vdb = _collection()
    try:
        results = vdb.similarity_search_with_score(q, k=20)
    except Exception as e:
        logger.warning("向量检索失败: %s", e)
        results = []

    if not results:
        return ([exact] if exact else []) + all_scripts

    sims = {
        doc.metadata.get("script_id", ""): 1.0 / (1.0 + float(score))
        for doc, score in results
    }

    scored: list[tuple[float, Script]] = []
    for script in all_scripts:
        sim = sims.get(script.script_id, 0.0)
        final = sim * SIMILARITY_WEIGHT + math.log(script.use_count + 1) * USE_COUNT_WEIGHT
        if exact and script.script_id == exact.script_id:
            final += HOTKEY_BONUS  # 精确 hotkey 命中额外加权
        if final > 0:
            scored.append((final, script))

    scored.sort(key=lambda x: x[0], reverse=True)
    result = [s for _, s in scored]
    if exact and exact.script_id not in {s.script_id for s in result}:
        result = [exact] + result
    return result


# ======================== 写 ========================

def save(title: str, code: str, prompt: str = "", suggested_hotkey: str = "") -> Script:
    """保存一个新脚本，返回 Script 对象。

    embed 模型不可用时不会抛出 — 仍写入元数据以便后续检索/编辑，
    只是 embedding 不会落盘。

    suggested_hotkey：AI 在生成脚本时建议的快捷键（用户在 _ask_hotkeys 阈值
    弹窗时优先使用）。空串 = 无建议（老调用点 / seed 脚本）。
    """
    script = Script(
        script_id=uuid.uuid4().hex,
        title=title,
        code=code,
        prompt=prompt,
        created_at=datetime.now().isoformat(),
        suggested_hotkey=suggested_hotkey,
    )
    vdb = _collection()
    try:
        vdb.delete(ids=[script.script_id])  # 防重：清掉同 id 的旧记录
    except Exception:
        pass
    try:
        vdb.add_documents([_script_doc(script)], ids=[script.script_id])
    except Exception as e:
        # 常见原因：ollama 没拉 embed model / 404 / 网络断。
        # metadata 已生成但没嵌入向量，列表/读 metadata 仍可用。
        logger.warning("save() 嵌入失败（%s 已写入元数据，但无向量）: %s", title, e)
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

def _meta_from_script(script: Script) -> dict:
    """Script → Chroma metadata。"""
    return {
        "script_id": script.script_id,
        "title": script.title,
        "code": script.code,
        "prompt": script.prompt,
        "use_count": script.use_count,
        "created_at": script.created_at,
        "hotkey": script.hotkey,
        "favorited": script.favorited,
        "last_used_at": script.last_used_at,
        "suggested_hotkey": script.suggested_hotkey,
    }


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
    vdb.add_documents([Document(page_content=doc, metadata=meta)], ids=[script_id])
    return True


def increment_use(script_id: str) -> None:
    """将指定脚本的 use_count +1，更新最后使用时间。只改 metadata，不重嵌入。"""
    s = get(script_id)
    if s is None:
        return
    try:
        _patch_metadata(script_id, {
            "use_count": s.use_count + 1,
            "last_used_at": datetime.now().isoformat(),
        })
    except Exception as e:
        logger.warning("更新 use_count 失败: %s", e)


def update_code(script_id: str, new_code: str) -> bool:
    """更新脚本代码（用户编辑后回写）。"""
    try:
        return _patch_metadata(script_id, {"code": new_code})
    except Exception as e:
        logger.warning("更新代码失败: %s", e)
        return False


# ======================== Hotkey / 收藏 ========================

_CHINESE_FILLERS = frozenset(("的", "了", "把", "被", "用", "在", "和", "与", "或", "之", "是", "我", "你", "他", "她", "它", "这", "那", "一个", "一些"))


def _chinese_chars(s: str) -> list[str]:
    """从字符串中提取所有汉字（按字返回）。"""
    return [c for c in s if "\u4e00" <= c <= "\u9fff"]


def propose_hotkey(title: str, max_len: int = 4, compact: bool = False) -> str:
    """从脚本标题自动生成候选快捷键。

    规则：
    - 空白分隔的多 token：取每个 token 的首字符
    - 单 token：
        compact=False: 取前 2 个字符（向后兼容）
        compact=True:  跳过常见连接词（的/了/把/...），再按字取首
    - 总长不超过 max_len，统一小写，去掉非字母数字
    """
    title = (title or "").strip()
    if not title:
        return ""
    parts = title.split()
    if len(parts) > 1:
        raw = "".join(p[0] for p in parts if p)
    else:
        if compact:
            chars = _chinese_chars(parts[0])
            filtered = [c for c in chars if c not in _CHINESE_FILLERS]
            if not filtered:
                filtered = chars
            raw = "".join(filtered[:max_len])
        else:
            raw = parts[0][:2]
    cleaned = re.sub(r"[^a-z0-9\u4e00-\u9fff]", "", raw.lower())
    return cleaned[:max_len]


def probe_hotkey(hotkey: str) -> Script | None:
    """检查 hotkey 是否已被占用（只查、不写）。返回占用者 Script，空键返回 None。"""
    hk = re.sub(r"\s+", "", (hotkey or "").lower())[:8]
    if not hk:
        return None
    return get_by_hotkey(hk)


def set_hotkey(script_id: str, hotkey: str) -> bool:
    """设置脚本的快捷键。空字符串或 None 视为清除。

    直接写库，不做冲突检查——调用方应先 probe_hotkey 判断（典型流程：
    probe → 用户确认覆盖 / 换键 → set_hotkey）。
    """
    hk = re.sub(r"\s+", "", (hotkey or "").lower())[:8]
    return _patch_metadata(script_id, {"hotkey": hk})


def suggest_suffix_hotkey(base: str) -> str | None:
    """base 被占时，返回 base2 / base3 / ... 中第一个未占用的（最多试 9）。全占用返回 None。"""
    hk = re.sub(r"\s+", "", (base or "").lower())[:6]  # 留位置给 1 位数字后缀
    for i in range(2, 11):
        candidate = f"{hk}{i}"
        if get_by_hotkey(candidate) is None:
            return candidate
    return None


def toggle_favorite(script_id: str) -> bool | None:
    """切换脚本的收藏状态，返回切换后的新值（None 表示脚本不存在）。"""
    s = get(script_id)
    if s is None:
        return None
    new_val = not s.favorited
    if _patch_metadata(script_id, {"favorited": new_val}):
        return new_val
    return None


# ======================== 首次启动 seed ========================

_SEEDED_FLAG = "__seeded__"


_last_seed_error: str = ""


def last_seed_error() -> str:
    """最近一次 seed_if_empty 期间捕获的 embed 错误信息。空字符串表示没有。"""
    return _last_seed_error


def seed_if_empty(seed_scripts: list[dict]) -> int:
    """脚本库为空时，注入预制脚本。批量嵌入省 9 次 HTTP；失败时逐个 fallback。"""
    global _last_seed_error
    vdb = _collection()
    if vdb.get()["ids"]:
        _last_seed_error = ""
        return 0
    _last_seed_error = ""

    valid = [spec for spec in seed_scripts if spec.get("title") and spec.get("code")]
    if not valid:
        return 0
    now = datetime.now().isoformat()
    scripts = [
        Script(
            script_id=uuid.uuid4().hex,
            title=spec["title"],
            code=spec["code"],
            prompt=spec.get("prompt", ""),
            created_at=now,
        )
        for spec in valid
    ]

    def _set_hk(s, spec):
        hk = spec.get("hotkey")
        if not hk:
            return
        try:
            set_hotkey(s.script_id, hk)
        except Exception as e:
            logger.warning("set_hotkey(%s) 失败: %s", s.script_id, e)

    # 批量 add_documents（happy path）
    try:
        vdb.add_documents(
            [_script_doc(s) for s in scripts],
            ids=[s.script_id for s in scripts],
        )
        for s, spec in zip(scripts, valid):
            _set_hk(s, spec)
        inserted = len(scripts)
    except Exception as e:
        # 失败时逐个 save（save 内部 catch embed 错，仍落 metadata）
        logger.warning("批量 seed 嵌入失败，逐个回退: %s", e)
        _last_seed_error = str(e)
        inserted = 0
        for spec in valid:
            try:
                _set_hk(save(title=spec["title"], code=spec["code"], prompt=spec.get("prompt", "")), spec)
                inserted += 1
            except Exception as e2:
                logger.warning("save 失败: %s", e2)
        return inserted

    # 写标记位（happy path 末尾）
    try:
        vdb.add_documents(
            [_script_doc(Script(script_id=_SEEDED_FLAG, title="(seed-marker)", code="", created_at=now))],
            ids=[_SEEDED_FLAG],
        )
    except Exception as e:
        logger.warning("写 seed 标记失败: %s", e)
        _last_seed_error = str(e)
    return inserted


def is_seeded() -> bool:
    """是否已经 seed 过。chroma 不可用时返回 False 让上层优雅降级。"""
    try:
        return _SEEDED_FLAG in _collection().get()["ids"]
    except Exception:
        return False

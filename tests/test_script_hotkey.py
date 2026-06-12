"""测试脚本历史新增的 hotkey / 收藏 / seed 等 API。"""

from __future__ import annotations

from jitap.Memory.script import (
    Script,
    clear,
    get_all,
    get_by_hotkey,
    get_favorites,
    get_hotkey_candidates,
    get_related,
    is_seeded,
    propose_hotkey,
    save,
    seed_if_empty,
    set_hotkey,
    toggle_favorite,
    update_code,
    increment_use,
)
from jitap.Memory.seed_scripts import SEED_SCRIPTS


# ---------- propose_hotkey ----------

def test_propose_hotkey_multitoken():
    assert propose_hotkey("PDF 提取") == "p提"
    assert propose_hotkey("Image Resize") == "ir"
    assert propose_hotkey("Test Connection API") == "tca"


def test_propose_hotkey_single_token():
    assert propose_hotkey("图片缩放") == "图片"
    assert propose_hotkey("hello") == "he"


def test_propose_hotkey_max_len():
    hk = propose_hotkey("a b c d e f g", max_len=4)
    assert len(hk) <= 4


def test_propose_hotkey_empty():
    assert propose_hotkey("") == ""
    assert propose_hotkey("   ") == ""


# ---------- set_hotkey / get_by_hotkey / clear via set_hotkey("") ----------

def test_set_and_get_by_hotkey(tmp_data_dir):
    clear()
    s = save("PDF 提取", "import pypdf")
    assert set_hotkey(s.script_id, "PT")
    found = get_by_hotkey("pt")  # 大小写不敏感
    assert found is not None
    assert found.script_id == s.script_id


def test_set_hotkey_normalizes(tmp_data_dir):
    clear()
    s = save("Foo", "x")
    set_hotkey(s.script_id, "  Pt Q  ")
    loaded = next(x for x in get_all() if x.script_id == s.script_id)
    assert loaded.hotkey == "ptq"


def test_set_hotkey_empty_clears(tmp_data_dir):
    clear()
    s = save("Foo", "x")
    set_hotkey(s.script_id, "abc")
    set_hotkey(s.script_id, "")
    loaded = next(x for x in get_all() if x.script_id == s.script_id)
    assert loaded.hotkey == ""


def test_get_by_hotkey_missing(tmp_data_dir):
    clear()
    assert get_by_hotkey("nope") is None


# ---------- 收藏 ----------

def test_toggle_favorite(tmp_data_dir):
    clear()
    s = save("foo", "x")
    assert toggle_favorite(s.script_id) is True
    assert toggle_favorite(s.script_id) is False
    favs = get_favorites()
    assert all(not s.favorited for s in get_all() if s.script_id not in {f.script_id for f in favs})


def test_get_favorites_empty(tmp_data_dir):
    clear()
    assert get_favorites() == []


# ---------- last_used_at ----------

def test_increment_use_updates_last_used(tmp_data_dir):
    clear()
    s = save("foo", "x")
    increment_use(s.script_id)
    loaded = next(x for x in get_all() if x.script_id == s.script_id)
    assert loaded.use_count == 1
    assert loaded.last_used_at != ""


# ---------- get_hotkey_candidates ----------

def test_get_hotkey_candidates_threshold(tmp_data_dir):
    clear()
    s_low = save("low", "x")
    s_high = save("high", "y")
    for _ in range(5):
        increment_use(s_high.script_id)
    for _ in range(2):
        increment_use(s_low.script_id)
    cands = get_hotkey_candidates(threshold=3)
    ids = {c.script_id for c in cands}
    assert s_high.script_id in ids
    assert s_low.script_id not in ids


def test_get_hotkey_candidates_excludes_with_hotkey(tmp_data_dir):
    clear()
    s = save("foo", "x")
    for _ in range(5):
        increment_use(s.script_id)
    set_hotkey(s.script_id, "fk")
    cands = get_hotkey_candidates(threshold=3)
    assert all(c.script_id != s.script_id for c in cands)


def test_get_hotkey_candidates_respects_limit(tmp_data_dir, fake_chroma):
    """验证 limit 截断。不需要真 ollama embed — fake_chroma fixture 短路。"""
    clear()
    ids = []
    for i in range(20):
        s = save(f"s_{i:02d}", f"x={i}")
        for _ in range(5 + i):
            increment_use(s.script_id)
        ids.append(s.script_id)
    cands = get_hotkey_candidates(threshold=3, limit=9)
    assert len(cands) == 9


# ---------- search via hotkey boost ----------

def test_get_related_hotkey_ranks_first(tmp_data_dir):
    clear()
    s_a = save("另一个脚本", "print(1)")
    for _ in range(10):
        increment_use(s_a.script_id)
    s_b = save("专门标记的", "print(2)")
    set_hotkey(s_b.script_id, "xx")
    results = get_related("xx")
    assert results[0].script_id == s_b.script_id


# ---------- seed ----------

def test_seed_if_empty_inserts(tmp_data_dir, fake_chroma):
    clear()
    n = seed_if_empty(SEED_SCRIPTS)
    assert n == len(SEED_SCRIPTS)
    assert is_seeded()
    assert len(get_all()) >= len(SEED_SCRIPTS)
    # 至少有一条带 hotkey
    assert any(s.hotkey for s in get_all())


def test_seed_if_empty_skips_when_present(tmp_data_dir, fake_chroma):
    clear()
    save("user-script", "x=1")
    n = seed_if_empty(SEED_SCRIPTS)
    assert n == 0
    # 不应 seed，且不应写标记
    assert not is_seeded()
    titles = [s.title for s in get_all()]
    assert "user-script" in titles
    for spec in SEED_SCRIPTS:
        assert spec["title"] not in titles


def test_seed_inserted_has_hotkey(tmp_data_dir, fake_chroma):
    clear()
    seed_if_empty(SEED_SCRIPTS)
    for s in get_all():
        for spec in SEED_SCRIPTS:
            if s.title == spec["title"] and spec.get("hotkey"):
                assert s.hotkey == spec["hotkey"]
                break


# ---------- Script dataclass 新字段 ----------

def test_script_dataclass_new_fields():
    s = Script(script_id="a", title="t", code="c", hotkey="hk", favorited=True, last_used_at="2026-01-01")
    assert s.hotkey == "hk"
    assert s.favorited is True
    assert s.last_used_at == "2026-01-01"
    # 新字段 suggested_hotkey
    assert s.suggested_hotkey == ""  # 默认空


def test_save_persists_suggested_hotkey(tmp_data_dir):
    """save 接受 suggested_hotkey 并写进 metadata；读回时还原。"""
    from jitap.Memory.script import save, get
    s = save("foo", "print(1)", prompt="x", suggested_hotkey="foo")
    assert s.suggested_hotkey == "foo"
    loaded = get(s.script_id)
    assert loaded is not None
    assert loaded.suggested_hotkey == "foo"


def test_probe_hotkey_returns_occupant(tmp_data_dir):
    """probe_hotkey 返回占用者 Script（不写），空键返回 None。"""
    from jitap.Memory.script import save, probe_hotkey, set_hotkey
    s = save("foo", "x")
    set_hotkey(s.script_id, "xy")
    assert probe_hotkey("xy").script_id == s.script_id
    assert probe_hotkey("XY").script_id == s.script_id  # 大小写不敏感
    assert probe_hotkey("zz") is None
    assert probe_hotkey("") is None


def test_set_hotkey_overwrites_silently(tmp_data_dir):
    """set_hotkey 直接写，不做冲突检查（旧行为：modal 已处理冲突）。"""
    from jitap.Memory.script import save, set_hotkey, get
    a = save("A", "x")
    b = save("B", "y")
    set_hotkey(a.script_id, "xy")
    set_hotkey(b.script_id, "xy")  # silent 覆盖：b 拿到 xy，a 不动（chroma 没有"同字段清空"语义）
    assert get(b.script_id).hotkey == "xy"
    assert get(a.script_id).hotkey == "xy"  # a 没被清（这是 _patch_metadata 的 get→改→upsert 行为）


def test_suggest_suffix_hotkey(tmp_data_dir):
    """suggest_suffix_hotkey 返回第一个未占用的 base+数字。"""
    from jitap.Memory.script import save, set_hotkey, suggest_suffix_hotkey
    a = save("A", "x")
    set_hotkey(a.script_id, "xy")
    assert suggest_suffix_hotkey("xy") == "xy2"
    set_hotkey(save("B", "y").script_id, "xy2")
    assert suggest_suffix_hotkey("xy") == "xy3"
    # base 太长（>6 字符）时截断成 6 字符再后缀
    assert suggest_suffix_hotkey("abcdefgh") == "abcdef2"


def test_get_suggested_hotkey_pending(tmp_data_dir):
    """只返回 use_count>=阈值 + 有 AI 建议 + 无 hotkey 的脚本。"""
    from jitap.Memory.script import save, increment_use, get_suggested_hotkey_pending
    s_no_ai = save("no_ai", "x")
    for _ in range(3):  # use_count=3，到阈值
        increment_use(s_no_ai.script_id)
    s_ai = save("ai", "y", suggested_hotkey="ai")
    for _ in range(3):  # use_count=3，到阈值
        increment_use(s_ai.script_id)
    s_ai_low = save("ai_low", "z", suggested_hotkey="low")
    increment_use(s_ai_low.script_id)  # use_count=1，不够

    pending = get_suggested_hotkey_pending(threshold=3)
    ids = {s.script_id for s in pending}
    assert s_ai.script_id in ids
    assert s_no_ai.script_id not in ids  # 无 AI 建议
    assert s_ai_low.script_id not in ids  # use_count 不够


def test_get_hotkey_candidates_ai_priority(tmp_data_dir):
    """get_hotkey_candidates 优先返回有 AI 建议的脚本。"""
    from jitap.Memory.script import save, increment_use, get_hotkey_candidates
    a = save("ai_priority", "x", suggested_hotkey="ap")
    for _ in range(5):
        increment_use(a.script_id)  # use_count=5
    b = save("no_ai_high", "y")
    for _ in range(10):
        increment_use(b.script_id)  # use_count=10 更高但无 AI 建议
    cands = get_hotkey_candidates(threshold=3)
    # AI 建议的 a 排第一
    assert cands[0].script_id == a.script_id



def test_get_top_orders_by_use_count(tmp_data_dir):
    """get_top 应按 use_count 降序，0-use 的按 created_at 降序。"""
    from jitap.Memory import script
    script.clear()
    s_low = script.save("a_low", "print(1)", prompt="x")
    s_mid = script.save("b_mid", "print(2)", prompt="y")
    s_high = script.save("c_high", "print(3)", prompt="z")
    for _ in range(5):
        script.increment_use(s_high.script_id)
    for _ in range(2):
        script.increment_use(s_mid.script_id)
    # s_low 不动，use_count=0
    top = script.get_top(limit=10)
    titles = [s.title for s in top]
    assert titles[0] == "c_high"
    assert titles[1] == "b_mid"
    assert titles[2] == "a_low"


def test_find_by_title_prefix(tmp_data_dir):
    """find_by_title 大小写不敏感，按前缀匹配。"""
    from jitap.Memory import script
    script.clear()
    script.save("Hello World", "print()", prompt="")
    script.save("Hello Python", "print()", prompt="")
    script.save("Goodbye", "print()", prompt="")
    found = script.find_by_title("hello", limit=5)
    assert len(found) == 2
    assert all("hello" in s.title.lower() for s in found)
    # 边界：没匹配
    assert script.find_by_title("zzz") == []
    # 边界：空字符串
    assert script.find_by_title("") == []


def test_delete_by_title(tmp_data_dir):
    """delete_by_title 按前缀删除，返回被删的列表。"""
    from jitap.Memory import script
    script.clear()
    script.save("PDF 合并", "print()", prompt="")
    script.save("PDF 拆分", "print()", prompt="")
    script.save("Word 转 PDF", "print()", prompt="")
    deleted = script.delete_by_title("PDF")
    assert len(deleted) == 2
    assert {s.title for s in deleted} == {"PDF 合并", "PDF 拆分"}
    # 剩下的
    remaining = script.get_all()
    assert len(remaining) == 1
    assert remaining[0].title == "Word 转 PDF"
    # 边界
    assert script.delete_by_title("") == []



def test_propose_hotkey_compact_skips_fillers():
    """compact 模式应跳过常见连接词（的/了/把/...）。"""
    from jitap.Memory.script import propose_hotkey
    # 跳过 "的"
    assert propose_hotkey("的图片缩放", compact=True) == "图片缩放"
    # 跳过 "把"
    assert propose_hotkey("把代码格式化", compact=True) == "代码格式化"[:4]
    # 无 filler 时跟旧模式不同：取前 4 字而非 2 字
    long = "列出当前目录"  # 6 字
    compact_result = propose_hotkey(long, compact=True)
    assert len(compact_result) == 4
    # 默认 compact=False 保持向后兼容
    assert propose_hotkey("图片缩放") == "图片"  # 老行为
    assert propose_hotkey("图片缩放", compact=False) == "图片"


# ---------- last_seed_error ----------

def test_last_seed_error_empty_on_success(tmp_data_dir, fake_chroma):
    """成功 seed 后 last_seed_error 应该是空字符串。"""
    from jitap.Memory.script import last_seed_error
    clear()
    seed_if_empty(SEED_SCRIPTS)
    assert last_seed_error() == ""


def test_seed_survives_embed_error(tmp_data_dir, monkeypatch):
    """embed 失败时 seed 不应崩，save 也能继续。"""
    from jitap.Memory import script as script_mod
    from jitap.Memory.vector_store import VectorStore

    class _FailChroma:
        def __init__(self):
            self._docs: dict = {}
        def get(self, ids=None, include=None, **kw):
            return {"ids": list(self._docs.keys()), "documents": [], "metadatas": []}
        def delete(self, ids=None, **kw):
            for i in ids or []:
                self._docs.pop(i, None)
        def add_documents(self, docs, ids=None, **kw):
            raise RuntimeError("simulated embed 404")
        def similarity_search(self, *a, **kw): return []
        def similarity_search_with_score(self, *a, **kw): return []
    monkeypatch.setattr(VectorStore, "get_collection", lambda self, name: _FailChroma())
    clear()
    # save 应当不抛、应当返回值
    s = script_mod.save("foo", "x=1")
    assert s.title == "foo"
    # add_documents 抛错，但 inserted 计数仍会走 — seed 应返回 5
    n = script_mod.seed_if_empty(SEED_SCRIPTS)
    assert n == len(SEED_SCRIPTS), f"expected {len(SEED_SCRIPTS)}, got {n}"
    # 标记位 add_documents 失败 → last_seed_error 应被设置
    assert "embed" in script_mod.last_seed_error().lower()

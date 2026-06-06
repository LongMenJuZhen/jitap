"""测试脚本历史新增的 hotkey / 收藏 / seed 等 API。"""

from __future__ import annotations

from Memory.script import (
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
from Memory.seed_scripts import SEED_SCRIPTS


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


def test_get_hotkey_candidates_respects_limit(tmp_data_dir):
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

def test_seed_if_empty_inserts(tmp_data_dir):
    clear()
    n = seed_if_empty(SEED_SCRIPTS)
    assert n == len(SEED_SCRIPTS)
    assert is_seeded()
    assert len(get_all()) >= len(SEED_SCRIPTS)
    # 至少有一条带 hotkey
    assert any(s.hotkey for s in get_all())


def test_seed_if_empty_skips_when_present(tmp_data_dir):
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


def test_seed_inserted_has_hotkey(tmp_data_dir):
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

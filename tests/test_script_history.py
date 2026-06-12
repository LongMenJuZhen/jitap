"""测试脚本历史（纯函数式 API）。"""

from __future__ import annotations

from jitap.Memory.script import get, get_all, get_related, save, remove, increment_use, update_code, clear


def test_save_and_get(tmp_data_dir):
    s = save("PDF 提取", "import pypdf\n", "把 PDF 转 txt")
    assert s.script_id
    assert s.title == "PDF 提取"
    assert s.code == "import pypdf\n"
    loaded = get(s.script_id)
    assert loaded is not None
    assert loaded.title == s.title
    print(f"  [✓] save + get: {s.script_id[:8]}...")


def test_increment_use(tmp_data_dir):
    s = save("counter", "x=0", "counter test")
    for _ in range(3):
        increment_use(s.script_id)
    loaded = get(s.script_id)
    assert loaded.use_count == 3
    print(f"  [✓] increment_use: {loaded.use_count}")


def test_update_code(tmp_data_dir):
    s = save("orig", "x=1")
    ok = update_code(s.script_id, "x=999")
    assert ok
    assert get(s.script_id).code == "x=999"
    print(f"  [✓] update_code")


def test_remove(tmp_data_dir):
    s = save("to remove", "x=1")
    assert remove(s.script_id)
    assert get(s.script_id) is None
    print(f"  [✓] remove")


def test_get_all_sorted(tmp_data_dir):
    clear()
    s1 = save("low", "x=1", "low")
    s2 = save("mid", "x=2", "mid")
    s3 = save("high", "x=3", "high")
    for _ in range(5):
        increment_use(s3.script_id)
    for _ in range(2):
        increment_use(s2.script_id)
    all_scripts = get_all()
    assert [s.title for s in all_scripts[:3]] == ["high", "mid", "low"]
    print(f"  [✓] get_all: {[s.title for s in all_scripts]}")


def test_empty_query(tmp_data_dir):
    clear()
    save("a", "x=1", "a")
    save("b", "x=2", "b")
    s_c = save("c", "x=3", "c")
    increment_use(s_c.script_id)
    result = get_related("")
    assert result[0].title == "c"
    print(f"  [✓] 空查询")


def test_semantic_search(tmp_data_dir):
    clear()
    save("PDF 提取", "import pypdf\nread_pdf", "把 PDF 转 txt")
    save("图片缩放", "from PIL import Image\nresize", "缩小图片")
    save("RSS 解析", "import feedparser\nparse", "解析 RSS")
    result = get_related("PDF 处理")
    assert "PDF" in result[0].title
    print(f"  [✓] 语义命中: '{result[0].title}'")


def test_unique_ids(tmp_data_dir):
    clear()
    s1 = save("foo", "x=1")
    s2 = save("foo", "x=2")
    assert s1.script_id != s2.script_id
    print(f"  [✓] 唯一 id")


def test_special_chars_code(tmp_data_dir):
    clear()
    code = '# 中文\nimport "quotes"\n\ndef f():\n    """三引号"""\n    return 1'
    s = save("special", code)
    assert get(s.script_id).code == code
    print(f"  [✓] 特殊字符保留")

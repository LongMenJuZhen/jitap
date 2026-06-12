"""测试新功能。"""

from __future__ import annotations

from jitap.TUI.main import _summarize_output


def test_summarize_success_with_output():
    summary = _summarize_output("Hello\nDone.\n", "", 0)
    assert "成功" in summary
    assert "Done" in summary


def test_summarize_success_no_output():
    summary = _summarize_output("", "", 0)
    assert "成功" in summary
    assert "无输出" in summary


def test_summarize_failure_shows_error():
    summary = _summarize_output("", "ValueError: bad\n", 1)
    assert "失败" in summary
    assert "exit 1" in summary


def test_summarize_detects_traceback():
    summary = _summarize_output("Traceback\nValueError", "", 0)
    assert "traceback" in summary.lower() or "🐛" in summary


def test_hotkey_top9(tmp_data_dir, fake_chroma):
    """验证 get_all 排序。fake_chroma fixture 短路 ollama embed。"""
    from jitap.Memory.script import save, get_all, increment_use, clear
    clear()
    for i in range(12):
        s = save(f"script_{i:02d}", f"x={i}", f"task {i}")
        for _ in range(12 - i):
            increment_use(s.script_id)
    top9 = get_all()[:9]
    assert len(top9) == 9
    assert top9[0].title == "script_00"
    print(f"  [✓] 热键 top9")


def test_status_text():
    """JitapApp 应该能构造。"""
    from jitap.TUI.main import JitapApp
    # 仅 import 验证不崩
    assert JitapApp is not None

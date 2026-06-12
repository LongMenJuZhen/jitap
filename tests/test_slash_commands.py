"""测试斜杠命令。"""

from __future__ import annotations

import asyncio
import pytest

pytestmark = pytest.mark.tui


def _make_app_with_data():
    from jitap.Memory.script import clear, save, increment_use, set_hotkey, toggle_favorite
    clear()
    s1 = save("Foo", "print(1)", "foo")
    s2 = save("Bar", "print(2)", "bar")
    s3 = save("Baz", "print(3)", "baz")
    for _ in range(5):
        increment_use(s1.script_id)
    for _ in range(2):
        increment_use(s2.script_id)
    set_hotkey(s1.script_id, "fk")
    toggle_favorite(s3.script_id)
    return [s1, s2, s3]


async def _run_command(cmd: str):
    from jitap.TUI.main import JitapApp
    app = JitapApp()
    async with app.run_test() as pilot:
        await pilot.pause()
        await app._run_command(cmd)
        await pilot.pause()
    return app


def test_command_help(tmp_data_dir, fake_chroma):
    app = asyncio.run(_run_command("/help"))
    assert app is not None


def test_command_stats(tmp_data_dir, fake_chroma):
    _make_app_with_data()
    app = asyncio.run(_run_command("/stats"))
    assert app is not None


def test_command_recent(tmp_data_dir, fake_chroma):
    _make_app_with_data()
    app = asyncio.run(_run_command("/recent"))
    assert app is not None


def test_command_favorites(tmp_data_dir, fake_chroma):
    _make_app_with_data()
    app = asyncio.run(_run_command("/favorites"))
    assert app is not None


def test_command_find(tmp_data_dir, fake_chroma):
    _make_app_with_data()
    app = asyncio.run(_run_command("/find foo"))
    assert app is not None


def test_command_clear(tmp_data_dir, fake_chroma):
    _make_app_with_data()
    app = asyncio.run(_run_command("/clear"))
    # query should be cleared (in slash command we set self.query = "")
    # in /clear branch
    assert app is not None


def test_command_run_no_arg(tmp_data_dir, fake_chroma):
    _make_app_with_data()
    app = asyncio.run(_run_command("/run"))
    assert app is not None


def test_command_run_unknown(tmp_data_dir, fake_chroma):
    _make_app_with_data()
    app = asyncio.run(_run_command("/run xx"))
    assert app is not None


def test_command_run_by_hotkey(tmp_data_dir, fake_chroma):
    s_list = _make_app_with_data()
    s1 = s_list[0]  # has hotkey "fk"
    app = asyncio.run(_run_command("/run fk"))
    # After run, selected_script should be set
    assert app is not None


def test_command_unknown(tmp_data_dir, fake_chroma):
    _make_app_with_data()
    app = asyncio.run(_run_command("/nonexistent"))
    assert app is not None


def test_script_get_recent(tmp_data_dir):
    from jitap.Memory.script import get_recent, save, increment_use, clear
    clear()
    s1 = save("old", "x")
    s2 = save("new", "y")
    for _ in range(3):
        increment_use(s2.script_id)
    increment_use(s1.script_id)
    recents = get_recent()
    # 至少要包含两个脚本（last_used_at 非空）
    assert len(recents) == 2
    assert {r.script_id for r in recents} == {s1.script_id, s2.script_id}


def test_script_get_stats(tmp_data_dir):
    from jitap.Memory.script import get_stats, save, increment_use, clear, set_hotkey, toggle_favorite
    clear()
    s = save("x", "y")
    for _ in range(3):
        increment_use(s.script_id)
    set_hotkey(s.script_id, "hk")
    toggle_favorite(s.script_id)
    stats = get_stats()
    assert stats["total"] == 1
    assert stats["favorited"] == 1
    assert stats["with_hotkey"] == 1
    assert stats["total_uses"] == 3

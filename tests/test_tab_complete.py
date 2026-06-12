"""测试 Tab 补全。"""

from __future__ import annotations

import asyncio
import pytest

pytestmark = pytest.mark.tui


def test_tab_complete_by_hotkey(tmp_data_dir):
    from jitap.Memory.script import clear, save, set_hotkey
    from jitap.TUI.main import JitapApp
    clear()
    s = save("PDF 提取", "x")
    set_hotkey(s.script_id, "pt")

    async def _run():
        app = JitapApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            app._last_query = "pt"
            app._try_complete()
            await pilot.pause()
            return app.query

    q = asyncio.run(_run())
    assert q == "PDF 提取"


def test_tab_complete_by_title_prefix(tmp_data_dir):
    from jitap.Memory.script import clear, save
    from jitap.TUI.main import JitapApp
    clear()
    save("PDF 提取", "x")
    save("PDF 转图片", "y")
    save("其他脚本", "z")

    async def _run():
        app = JitapApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            app._last_query = "PDF"
            app._try_complete()
            await pilot.pause()
            return app.query

    q = asyncio.run(_run())
    assert q.startswith("PDF")


def test_tab_complete_no_match(tmp_data_dir):
    from jitap.Memory.script import clear
    from jitap.TUI.main import JitapApp
    clear()

    async def _run():
        app = JitapApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            app._last_query = "xyznomatch"
            app._try_complete()
            await pilot.pause()
            return app._last_query

    last = asyncio.run(_run())
    # \u6ca1\u6709\u5339\u914d\u65f6\uff0c_last_query \u4e0d\u53d8
    assert last == "xyznomatch"


def test_tab_complete_ignores_slash(tmp_data_dir):
    from jitap.Memory.script import clear
    from jitap.TUI.main import JitapApp
    clear()

    async def _run():
        app = JitapApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            app._last_query = "/list"
            app._try_complete()
            await pilot.pause()
            return app._last_query

    last = asyncio.run(_run())
    # \u4e0d\u4f1a\u8865\u5168
    assert last == "/list"

"""测试脚本浏览器和确认弹窗。"""

from __future__ import annotations

import asyncio
import pytest

pytestmark = pytest.mark.tui


def test_browser_compose_empty(tmp_data_dir):
    from jitap.Memory.script import clear
    from jitap.TUI.main import ScriptsBrowserScreen
    clear()
    s = ScriptsBrowserScreen()
    assert s.scripts == []
    assert s.selected_idx == 0


def test_browser_compose_with_scripts(tmp_data_dir, fake_chroma):
    from jitap.Memory.script import clear, save
    from jitap.TUI.main import ScriptsBrowserScreen
    clear()
    save("Foo", "x", "foo")
    save("Bar", "y", "bar")
    s = ScriptsBrowserScreen()
    titles = [x.title for x in s.scripts]
    assert "Foo" in titles
    assert "Bar" in titles


def test_confirm_screen_dismiss_false():
    from jitap.TUI.main import ConfirmScreen, JitapApp

    async def _run():
        app = JitapApp()
        result = {}
        async with app.run_test() as pilot:
            await pilot.pause()
            screen = ConfirmScreen("test?")
            app.push_screen(screen, lambda r: result.update({"r": r}))
            await pilot.pause()
            await pilot.click("#cf-no")
            await pilot.pause()
        return result.get("r")

    assert asyncio.run(_run()) is False


def test_confirm_screen_dismiss_true():
    from jitap.TUI.main import ConfirmScreen, JitapApp

    async def _run():
        app = JitapApp()
        result = {}
        async with app.run_test() as pilot:
            await pilot.pause()
            screen = ConfirmScreen("test?")
            app.push_screen(screen, lambda r: result.update({"r": r}))
            await pilot.pause()
            await pilot.click("#cf-yes")
            await pilot.pause()
        return result.get("r")

    assert asyncio.run(_run()) is True


def test_browser_favorite_action(tmp_data_dir):
    from jitap.Memory.script import clear, save, toggle_favorite
    from jitap.TUI.main import ScriptsBrowserScreen
    clear()
    s = save("foo", "x")
    new = toggle_favorite(s.script_id)
    assert new is True
    browser = ScriptsBrowserScreen()
    found = next((x for x in browser.scripts if x.script_id == s.script_id), None)
    assert found is not None
    assert found.favorited is True

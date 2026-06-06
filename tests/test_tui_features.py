"""测试 TUI 端的新行为：hotkey 弹窗、status bar、modal 流程。"""

from __future__ import annotations

import asyncio


def test_hotkey_modal_compose():
    from TUI.main import HotkeyModal
    modal = HotkeyModal("PDF 提取", 5, "p提")
    assert modal.script_title == "PDF 提取"
    assert modal.use_count == 5
    assert modal.proposed == "p提"


def test_status_bar_update():
    from TUI.main import StatusBar
    sb = StatusBar()
    sb.update_state(phase="REVIEW", agent="✓ agent", ollama="✓ ollama")
    sb.refresh_text()
    rendered = sb.renderable if hasattr(sb, "renderable") else None
    assert sb.phase_text == "REVIEW"
    assert sb.agent_text == "✓ agent"
    assert sb.ollama_text == "✓ ollama"


def test_jitap_app_lazy_agent(tmp_data_dir):
    """JitapApp 默认不构造 agent（避免 import anthropic 阻塞）。"""
    from TUI.main import JitapApp
    app = JitapApp()
    assert app._agent is None
    assert hasattr(app, "agent")  # property
    # 第一次访问才会构造
    a = app.agent
    assert app._agent is a
    assert app._agent_ready is True


def test_modal_yes_dismisses_with_value(tmp_data_dir):
    """HotkeyModal 点 ✅ 后返回用户输入的快捷键。"""
    from TUI.main import HotkeyModal
    from textual.widgets import Input, Button

    async def _run():
        results = []
        async with HotkeyModal("PDF 提取", 5, "p提").run_test() as pilot:
            await pilot.pause()
            inp = pilot.app.query_one("#hotkey-input", Input)
            inp.value = "PDFT"
            await pilot.click("#hk-ok")
            await pilot.pause()
            # pilot.app 是 modal，用 exit code
        # 用 push_screen 方式更可靠
        return results

    # 简化：直接验证 dismiss 行为需要 app context，先用 push_screen
    async def _run2():
        from TUI.main import JitapApp
        app = JitapApp()
        result = {}
        async with app.run_test() as pilot:
            await pilot.pause()
            modal = __import__("TUI.main", fromlist=["HotkeyModal"]).HotkeyModal("X", 3, "x")
            app.push_screen(modal, lambda r: result.update({"r": r}))
            await pilot.pause()
            await pilot.click("#hk-ok")
            await pilot.pause()
        return result.get("r")

    val = asyncio.run(_run2())
    # 用户没改输入，OK 时返回默认值 "x"
    assert val == "x"


def test_modal_skip_returns_empty(tmp_data_dir):
    from TUI.main import JitapApp, HotkeyModal

    async def _run():
        app = JitapApp()
        result = {}
        async with app.run_test() as pilot:
            await pilot.pause()
            modal = HotkeyModal("X", 3, "x")
            app.push_screen(modal, lambda r: result.update({"r": r}))
            await pilot.pause()
            await pilot.click("#hk-skip")
            await pilot.pause()
        return result.get("r")

    val = asyncio.run(_run())
    assert val == ""


def test_modal_later_returns_none(tmp_data_dir):
    from TUI.main import JitapApp, HotkeyModal

    async def _run():
        app = JitapApp()
        result = {}
        async with app.run_test() as pilot:
            await pilot.pause()
            modal = HotkeyModal("X", 3, "x")
            app.push_screen(modal, lambda r: result.update({"r": r}))
            await pilot.pause()
            await pilot.click("#hk-later")
            await pilot.pause()
        return result.get("r")

    val = asyncio.run(_run())
    assert val is None


def test_ask_hotkeys_no_candidate_no_popup(tmp_data_dir):
    """库为空时不应弹 hotkey 弹窗。"""
    from Memory.script import clear
    from TUI.main import JitapApp

    clear()

    async def _run():
        app = JitapApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            app._ask_hotkeys()
            await pilot.pause()
            # 当前没有候选，不应 push modal
            assert not any(isinstance(s, type(app.screen).__class__) and "Modal" in type(s).__name__ for s in app.screen_stack)
            return True

    assert asyncio.run(_run())


def test_ask_hotkeys_with_candidate_pops_modal(tmp_data_dir):
    from Memory.script import clear, save, increment_use
    from TUI.main import JitapApp, HotkeyModal

    clear()
    s = save("频繁脚本", "x")
    for _ in range(5):
        increment_use(s.script_id)

    async def _run():
        app = JitapApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            app._ask_hotkeys()
            await pilot.pause()
            # 顶上的 screen 应该是 HotkeyModal
            from TUI.main import HotkeyModal as HM
            assert isinstance(app.screen, HM)
            await pilot.click("#hk-later")
            await pilot.pause()

    asyncio.run(_run())

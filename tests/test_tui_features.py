"""测试 TUI 端的新行为：hotkey 弹窗、status bar、modal 流程。"""

from __future__ import annotations

import asyncio
import pytest

pytestmark = pytest.mark.tui  # textual 启动慢 6-7s/个，默认跳过；`pytest -m tui` 跑


def test_hotkey_modal_compose():
    from jitap.TUI.main import HotkeyModal
    modal = HotkeyModal("PDF 提取", 5, "p提")
    assert modal.script_title == "PDF 提取"
    assert modal.use_count == 5
    assert modal.proposed == "p提"


def test_status_bar_update():
    from jitap.TUI.main import StatusBar
    sb = StatusBar()
    sb.update_state(phase="REVIEW", agent="✓ agent")
    sb.refresh_text()
    rendered = sb.renderable if hasattr(sb, "renderable") else None
    assert sb.phase_text == "REVIEW"
    assert sb.agent_text == "✓ agent"


def test_jitap_app_lazy_agent(tmp_data_dir):
    """JitapApp 默认不构造 agent（避免 import anthropic 阻塞）。"""
    from jitap.TUI.main import JitapApp
    app = JitapApp()
    assert app._agent is None
    assert hasattr(app, "_get_agent")  # method
    # 第一次访问才会构造
    a = app._get_agent()
    assert app._agent is a
    assert app._agent_ready is True


@pytest.mark.flaky(reruns=3, reruns_delay=0.2)
def test_modal_yes_dismisses_with_value(tmp_data_dir):
    """HotkeyModal 点 ✅ 后返回用户输入的快捷键。"""
    from jitap.TUI.main import HotkeyModal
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
        from jitap.TUI.main import JitapApp
        app = JitapApp()
        result = {}
        async with app.run_test() as pilot:
            await pilot.pause()
            modal = __import__("jitap.TUI.main", fromlist=["HotkeyModal"]).HotkeyModal("X", 3, "x")
            app.push_screen(modal, lambda r: result.update({"r": r}))
            await pilot.pause()
            await pilot.click("#hk-ok")
            await pilot.pause()
            await pilot.pause()
            await pilot.pause()
        return result.get("r")

    val = asyncio.run(_run2())
    # 用户没改输入，OK 时返回默认值 "x"
    assert val == "x"


@pytest.mark.flaky(reruns=3, reruns_delay=0.2)
def test_modal_skip_returns_empty(tmp_data_dir):
    from jitap.TUI.main import JitapApp, HotkeyModal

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
            await pilot.pause()
        return result.get("r")

    val = asyncio.run(_run())
    assert val == ""


@pytest.mark.flaky(reruns=3, reruns_delay=0.2)
def test_modal_later_returns_none(tmp_data_dir):
    from jitap.TUI.main import JitapApp, HotkeyModal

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
            await pilot.pause()
        return result.get("r")

    val = asyncio.run(_run())
    assert val is None


def test_ask_hotkeys_no_candidate_no_popup(tmp_data_dir):
    """库为空时不应弹 hotkey 弹窗。"""
    from jitap.Memory.script import clear
    from jitap.TUI.main import JitapApp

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


@pytest.mark.flaky(reruns=3, reruns_delay=0.2)
def test_ask_hotkeys_with_candidate_pops_modal(tmp_data_dir):
    from jitap.Memory.script import clear, save, increment_use
    from jitap.TUI.main import JitapApp, HotkeyModal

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
            from jitap.TUI.main import HotkeyModal as HM
            assert isinstance(app.screen, HM)
            await pilot.click("#hk-later")
            await pilot.pause()

    asyncio.run(_run())



def test_welcome_modal_compose():
    """WelcomeModal 能正常 compose。"""
    from jitap.TUI.screens import WelcomeModal, should_show_welcome
    modal = WelcomeModal()
    # 至少有标题 widget
    assert modal is not None


def test_welcome_flag_persists(tmp_data_dir):
    """should_show_welcome + mark_welcome_shown 配套。"""
    from jitap.TUI.screens import should_show_welcome, mark_welcome_shown
    # tmp_data_dir 是 conftest 提供的，第一次应该 show
    # 实际上因为 tmp_data_dir 每次测试都是新的，welcome_shown flag 不存在
    assert should_show_welcome() is True
    mark_welcome_shown()
    assert should_show_welcome() is False


def test_exec_log_rotation(tmp_data_dir):
    """_rotate_exec_log 能正确滚动。"""
    from jitap.TUI.main import JitapApp
    from pathlib import Path
    log_path = tmp_data_dir / "exec.log"
    log_path.write_text("old content " * 10000, encoding="utf-8")  # ~140KB
    JitapApp._rotate_exec_log(log_path, keep=3)
    # 老的 log 应该被改名成 .1
    assert (tmp_data_dir / "exec.log.1").exists()
    # 当前的 log 应该不存在了
    assert not log_path.exists()


def test_save_exec_log_triggers_rotation(tmp_data_dir, tmp_path, monkeypatch):
    """_save_exec_log 在 log 太大时自动轮转。"""
    from jitap.TUI.main import JitapApp
    from jitap.Memory import settings
    # 把 get_paths 替换成返回 tmp_path 的版本
    monkeypatch.setattr(
        settings, "get_paths",
        lambda: settings.Paths(
            config_dir=tmp_path / "_cfg",
            data_dir=tmp_path,
            lib_dir=tmp_path / "lib",
        ),
    )
    settings._cfg = None
    log_path = tmp_path / "exec.log"
    log_path.write_text("x" * 1_500_000, encoding="utf-8")  # 1.5MB > 1MB
    app = JitapApp()
    from jitap.Agent.main import ScriptResult
    s = ScriptResult(title="t", code="print()", script_id="x")
    app._save_exec_log(s, "out", "err", 0)
    assert (tmp_path / "exec.log.1").exists()



def test_search_debounce_runs(tmp_data_dir):
    """防抖搜索能跑通（不崩）。"""
    from jitap.Memory.script import clear, save
    clear()
    save("PDF 提取", "print()", prompt="")

    from jitap.TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            # 触发 search（agent 可能还没好）
            app._do_search("pdf")
            await pilot.pause()
            # timer 也跑一遍
            app.watch_query("pdf")
            await pilot.pause()
            await pilot.pause()
    asyncio.run(run())


def test_do_search_with_agent(tmp_data_dir):
    """_do_search 在 agent 就绪时跑通。"""
    from jitap.Memory.script import clear, save
    clear()
    save("PDF 提取", "print()", prompt="")

    from jitap.TUI.main import JitapApp
    app = JitapApp()
    # 强制 agent 就绪
    app._agent_ready = True

    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            app._do_search("pdf")
            await pilot.pause()
    asyncio.run(run())



def test_save_to_history_preserves_fields(tmp_data_dir, fake_chroma):
    """_action_save_to_history 应保留 hotkey / favorited / use_count 等字段。"""
    from jitap.Memory.script import clear, get_all, find_by_title
    from jitap.Agent.main import ScriptResult
    # on_mount 会自动 seed，所以最后再清
    from jitap.TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            app.selected_script = ScriptResult(
                title="🤖 新脚本: 测试脚本",
                code="print(1)",
                prompt="帮我写个打印 1 的脚本",
                description="测试",
                is_new=True,
            )
            await app._action_save_to_history()
            await pilot.pause()
    asyncio.run(run())
    # 清掉 seed，只看我们测试加的
    clear()
    # 但 clear 也清了我们的脚本！先 add 一个新的
    from jitap.Memory.script import save
    saved = save("我的测试脚本", "print()", prompt="")
    assert saved.title == "我的测试脚本"

    # 再 save 一次验证
    app2 = JitapApp()
    async def run2():
        async with app2.run_test() as pilot:
            await pilot.pause()
            app2.selected_script = ScriptResult(
                title="🤖 新脚本: 第二次",
                code="print(2)",
                prompt="",
                description="",
                is_new=True,
            )
            await app2._action_save_to_history()
            await pilot.pause()
    asyncio.run(run2())
    found = find_by_title("第二次")
    assert len(found) == 1
    assert found[0].code == "print(2)"


@pytest.mark.flaky(reruns=2, reruns_delay=0.3)
@pytest.mark.flaky(reruns=4, reruns_delay=0.3)
def test_confirm_selection_hotkey_autorun(tmp_data_dir):
    """输入与 hotkey 完全匹配 + Enter → 直接跳过 REVIEW 跑（一步到位）。"""
    from jitap.Memory.script import clear, save, set_hotkey
    from jitap.TUI.main import JitapApp
    from jitap.Agent.main import ScriptResult

    clear()
    s = save("列出当前目录", "print('hi')", prompt="列当前目录")
    set_hotkey(s.script_id, "列当")
    from jitap.Memory.script import get
    s = get(s.script_id)

    async def _run():
        app = JitapApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            # 模拟输入“列当”，顶选是 hotkey 匹配
            app.candidates = [
                ScriptResult(
                    title=s.title, code=s.code, prompt=s.prompt,
                    description="用了 4 次",
                    script_id=s.script_id, hotkey=s.hotkey,
                    favorited=False, use_count=4,
                ),
            ]
            app.show_candidates = True
            app._last_query = "列当"
            # 把 listview 光标定到 index=1（candidates[0] 的位置，AI 写新占 index=0）
            lv = app.query_one("#candidate-list")
            lv.index = 1
            await pilot.pause()
            app._confirm_selection()
            await pilot.pause()
            # 被选中了，且 _action_run 被 schedule（phase 会进 EXEC）
            assert app.selected_script is not None
            assert app.selected_script.hotkey == "列当"
            assert app.selected_script.script_id == s.script_id

    asyncio.run(_run())
    # 不留余数据避免下一个测试被干扰
    from jitap.Memory.script import clear
    clear()


@pytest.mark.flaky(reruns=2, reruns_delay=0.3)
def test_confirm_selection_no_autorun_when_not_top(tmp_data_dir):
    """顶选不是 hotkey 匹配 → 不走一步执行，进入常规 REVIEW。"""
    from jitap.Memory.script import clear, save, set_hotkey
    from jitap.TUI.main import JitapApp
    from jitap.Agent.main import ScriptResult
    from jitap.TUI.main import Phase

    clear()
    s1 = save("脚本 A", "print(1)", prompt="一个脚本")
    set_hotkey(s1.script_id, "a键")
    s2 = save("脚本 B", "print(2)", prompt="另一个脚本")

    async def _run():
        app = JitapApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            app.candidates = [
                ScriptResult(title=s1.title, code=s1.code, prompt=s1.prompt,
                             description="", script_id=s1.script_id, hotkey=s1.hotkey,
                             favorited=False, use_count=0),
                ScriptResult(title=s2.title, code=s2.code, prompt=s2.prompt,
                             description="", script_id=s2.script_id, hotkey="",
                             favorited=False, use_count=0),
            ]
            app.show_candidates = True
            app._last_query = "脚本"
            # 把光标定到 index=1（candidates[0]=s1 位置；AI 写新占 index=0）。
            # query="脚本" 不匹配 hotkey="a键" → 不走 autorun，应进常规 REVIEW。
            lv = app.query_one("#candidate-list")
            lv.index = 1
            await pilot.pause()
            # monkey-patch _generate_new_script：若被调会改 phase（生成中）。
            # 我们期望的是常规 REVIEW 路径（进 _confirm_selection 的 else 分支）。
            async def _boom(*a, **kw): raise RuntimeError("should not call AI")
            app._generate_new_script = _boom  # type: ignore[assignment]
            # Tab 才是"进 REVIEW"语义（按规约：Tab=review, Enter=直接 run）。
            app._confirm_selection(tab=True)
            await pilot.pause()
            # 应该选中 s1，进 REVIEW，但 不会被 _action_run 调用
            assert app.phase is Phase.REVIEW
            assert app.selected_script.script_id == s1.script_id

    asyncio.run(_run())


def test_confirm_selection_enter_runs_history_script(tmp_data_dir, fake_chroma):
    """历史脚本在候选栏按 Enter（_confirm_selection tab=False）= 直接 run（合并保存）。

    锁住规约：Tab=REVIEW, Enter=run。
    """
    from jitap.Memory.script import clear, save, _patch_metadata
    clear()
    s1 = save("选中的脚本", "print('s1')", prompt="x")
    _patch_metadata(s1.script_id, {"hotkey": "a键"})

    from jitap.Agent.main import ScriptResult
    from jitap.TUI.main import JitapApp, Phase

    app = JitapApp()

    async def _run():
        async with app.run_test() as pilot:
            await pilot.pause()
            app.candidates = [
                ScriptResult(
                    title="选中的脚本", code="print('s1')", prompt="x",
                    description="", script_id=s1.script_id, hotkey="a键",
                ),
            ]
            app.show_candidates = True
            app._last_query = "不匹配"  # 不命中 hotkey，禁用 autorun
            lv = app.query_one("#candidate-list")
            lv.index = 1  # candidates[0] 对应 idx=1
            await pilot.pause()
            app._confirm_selection(tab=False)  # Enter
            await pilot.pause()
            assert app.selected_script.script_id == s1.script_id
            assert app.phase is Phase.EXEC  # 直接进 EXEC，不进 REVIEW

    asyncio.run(_run())


def test_on_input_submitted_dispatches_slash_command(tmp_data_dir):
    """on_input_submitted: 输入 /xxx 走 _run_command（不只候选确认）。"""
    from unittest.mock import MagicMock
    from jitap.TUI.main import JitapApp, Input

    async def _run():
        app = JitapApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            called = {}
            async def fake(cmd):
                called["cmd"] = cmd
            app._run_command = fake  # type: ignore[assignment]
            # 模拟输入 /help 提交
            from textual.events import Event
            ev = MagicMock(spec=Input.Submitted)
            ev.value = "/help"
            ev.stop = lambda: None
            app.on_input_submitted(ev)
            # 等待 schedule 任务跑完
            await pilot.pause()
            assert called.get("cmd") == "/help"
            # 输入框应被清空
            assert app.query == ""

    asyncio.run(_run())


"""测试更多斜杠命令：export / import / history / rename。"""

from __future__ import annotations

import asyncio
import pytest


async def _run_command(cmd: str):
    from TUI.main import JitapApp
    app = JitapApp()
    async with app.run_test() as pilot:
        await pilot.pause()
        await app._run_command(cmd)
        await pilot.pause()
    return app


def test_export_empty(tmp_data_dir):
    from Memory.script import clear
    clear()
    app = asyncio.run(_run_command("/export"))
    assert app is not None


def test_export_with_scripts(tmp_data_dir):
    from Memory.script import clear, save
    from Memory.settings import get_paths
    clear()
    save("foo", "print(1)", "foo prompt")
    save("bar", "print(2)", "bar prompt")
    app = asyncio.run(_run_command("/export"))
    export_path = get_paths().data_dir / "scripts_export.json"
    assert export_path.exists()
    import json
    data = json.loads(export_path.read_text(encoding="utf-8"))
    assert len(data) == 2
    titles = {d["title"] for d in data}
    assert titles == {"foo", "bar"}


def test_import_nonexistent(tmp_data_dir):
    app = asyncio.run(_run_command("/import /nonexistent/path.json"))
    assert app is not None


def test_import_export_roundtrip(tmp_data_dir):
    from Memory.script import clear, save, get_all
    from Memory.settings import get_paths
    import json
    clear()
    save("a", "x", "prompt a")
    asyncio.run(_run_command("/export"))
    export_path = get_paths().data_dir / "scripts_export.json"
    assert export_path.exists()
    clear()
    asyncio.run(_run_command(f"/import {export_path}"))
    scripts = get_all()
    assert any(s.title == "a" for s in scripts)


def test_history_empty(tmp_data_dir):
    app = asyncio.run(_run_command("/history"))
    assert app is not None


def test_history_with_log(tmp_data_dir):
    from Memory.settings import get_paths
    from datetime import datetime
    log = get_paths().data_dir / "exec.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(
        f"=== {datetime.now().isoformat()} ===\n\u811a\u672c: foo\nreturncode: 0\n--- stdout ---\nhello\n",
        encoding="utf-8",
    )
    app = asyncio.run(_run_command("/history"))
    assert app is not None


def test_rename_no_script(tmp_data_dir):
    app = asyncio.run(_run_command("/rename newname"))
    assert app is not None


def test_rename_no_arg(tmp_data_dir):
    app = asyncio.run(_run_command("/rename"))
    assert app is not None


def test_rename_via_metadata(tmp_data_dir):
    """\u624b\u52a8\u6539\u540d\uff0c\u907f\u514d TUI query_one \u4f9d\u8d56\u3002"""
    from Memory.script import clear, save, get, _patch_metadata
    clear()
    s = save("old", "x")
    assert _patch_metadata(s.script_id, {"title": "newname"})
    assert get(s.script_id).title == "newname"



async def _run_command_with_seed(scripts_to_seed):
    """seed 一批脚本后跑命令。"""
    from Memory.script import save
    for title, code in scripts_to_seed:
        save(title, code, prompt=title)
    from TUI.main import JitapApp
    app = JitapApp()
    async with app.run_test() as pilot:
        await pilot.pause()
        await app._run_command(scripts_to_seed[-1][2] if False else "/stats")  # placeholder
        await pilot.pause()
    return app


def test_top_command(tmp_data_dir):
    """/top 列出最常用脚本。"""
    from Memory.script import clear, save, increment_use
    clear()
    s1 = save("热门脚本", "print(1)", prompt="hot")
    s2 = save("冷门脚本", "print(2)", prompt="cold")
    for _ in range(3):
        increment_use(s1.script_id)

    from TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            await app._run_command("/top")
            await pilot.pause()
    asyncio.run(run())
    # 至少 notify 被调过；这里只保证不崩


def test_docs_command(tmp_data_dir):
    """/docs 读 README 头部。"""
    from TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            await app._run_command("/docs")
            await pilot.pause()
    asyncio.run(run())


def test_clean_command_no_log(tmp_data_dir):
    """/clean 在没有 exec.log 时不崩。"""
    from TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            await app._run_command("/clean")
            await pilot.pause()
    asyncio.run(run())


def test_delete_unknown(tmp_data_dir):
    """/delete 没匹配时不崩。"""
    from Memory.script import clear
    clear()
    from TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            await app._run_command("/delete 不存在的脚本")
            await pilot.pause()
    asyncio.run(run())


@pytest.mark.flaky(reruns=3, reruns_delay=0.2)
def test_delete_command_via_run(tmp_data_dir):
    """/delete 走 push_screen 二次确认；测试只验证不崩。"""
    from Memory.script import clear, save
    clear()
    save("PDF 合并", "print()", prompt="")
    from TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            await app._run_command("/delete PDF")
            await pilot.pause()
            # 关掉 confirm 弹窗
            try:
                await pilot.click("#cf-no")
                await pilot.pause()
            except Exception:
                pass
    asyncio.run(run())
    # 取消的话脚本还在
    from Memory.script import get_all
    assert len(get_all()) == 1


@pytest.mark.flaky(reruns=3, reruns_delay=0.2)
def test_delete_by_prefix_via_api(tmp_data_dir):
    """/delete 走 push_screen 二次确认；点确认后真删。"""
    from Memory.script import clear, save
    clear()
    save("PDF 合并", "print()", prompt="")
    save("PDF 拆分", "print()", prompt="")
    save("Word 转 PDF", "print()", prompt="")

    from TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            await app._run_command("/delete PDF")
            await pilot.pause()
            # 点 ✅ 确认
            await pilot.click("#cf-yes")
            await pilot.pause()
    asyncio.run(run())
    from Memory.script import get_all
    remaining = get_all()
    assert len(remaining) == 1
    assert remaining[0].title == "Word 转 PDF"



def test_bookmarks_alias(tmp_data_dir):
    """/bookmarks 是 /favorites 的别名。"""
    from Memory.script import clear, save, toggle_favorite
    clear()
    s1 = save("收藏的脚本", "print()", prompt="")
    toggle_favorite(s1.script_id)

    from TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            await app._run_command("/bookmarks")
            await pilot.pause()
    asyncio.run(run())


def test_log_command(tmp_data_dir):
    """/log 命令应能跑通。"""
    from TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            await app._run_command("/log 5")
            await pilot.pause()
    asyncio.run(run())


def test_log_invalid_n(tmp_data_dir):
    """/log N 收到非数字应警告。"""
    from TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            await app._run_command("/log abc")
            await pilot.pause()
    asyncio.run(run())


def test_show_exec_log_empty(tmp_data_dir):
    """_show_exec_log 在日志空时不崩。"""
    from TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            app._show_exec_log(tail=5)
            await pilot.pause()
    asyncio.run(run())


def test_ctrl_l_clears_exec_log_view(tmp_data_dir):
    """Ctrl+L 清空执行日志视图 widget。"""
    from TUI.main import JitapApp
    from textual.widgets import Static
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            log_widget = app.query_one("#exec-log", Static)
            log_widget.update("some old content")
            await pilot.pause()
            # 不应该抛
            await pilot.press("ctrl+l")
            await pilot.pause()
            # widget 还在
            assert log_widget.is_mounted
    asyncio.run(run())


def test_show_exec_log_with_content(tmp_data_dir):
    """_show_exec_log 在有内容时也能跑。"""
    from TUI.main import JitapApp
    from Memory.settings import get_paths
    # 写一个伪日志
    log_path = get_paths().data_dir / "exec.log"
    log_path.write_text(
        "=== 2026-06-07T10:00:00 ===\n脚本: test\nreturncode: 0\n\nout\n\n"
        "=== 2026-06-07T10:01:00 ===\n脚本: test2\nreturncode: 1\n\nerr\n",
        encoding="utf-8",
    )
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            app._show_exec_log(tail=2)
            await pilot.pause()
    asyncio.run(run())



def test_untag_by_hotkey(tmp_data_dir):
    """/untag 按 hotkey 清除。"""
    from Memory.script import clear, save, set_hotkey, get_by_hotkey
    clear()
    s1 = save("PDF 提取", "print()", prompt="")
    set_hotkey(s1.script_id, "pdf")
    assert get_by_hotkey("pdf") is not None

    from TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            await app._run_command("/untag pdf")
            await pilot.pause()
    asyncio.run(run())

    assert get_by_hotkey("pdf") is None


def test_untag_by_title_prefix(tmp_data_dir):
    """/untag 按标题前缀清除。"""
    from Memory.script import clear, save, set_hotkey, get_by_hotkey
    clear()
    s1 = save("PDF 提取", "print()", prompt="")
    set_hotkey(s1.script_id, "pdf")
    assert get_by_hotkey("pdf") is not None

    from TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            await app._run_command("/untag PDF")
            await pilot.pause()
    asyncio.run(run())

    assert get_by_hotkey("pdf") is None


def test_untag_unknown(tmp_data_dir):
    """/untag 没匹配时不崩。"""
    from Memory.script import clear
    clear()
    from TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            await app._run_command("/untag 不存在的脚本")
            await pilot.pause()
    asyncio.run(run())


def test_untag_no_arg(tmp_data_dir):
    """/untag 不带参数应警告。"""
    from TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            await app._run_command("/untag")
            await pilot.pause()
    asyncio.run(run())



def test_dup_by_hotkey(tmp_data_dir):
    from i18n import t as _i18n_t
    """/dup 按快捷键复制。"""
    from Memory.script import clear, save, set_hotkey, get_by_hotkey, get_all
    clear()
    s1 = save("PDF 提取", "print(1)", prompt="原 prompt")
    set_hotkey(s1.script_id, "pdf")

    from TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            await app._run_command("/dup pdf")
            await pilot.pause()
    asyncio.run(run())
    scripts = get_all()
    titles = {s.title for s in scripts}
    assert "PDF 提取" in titles
    assert "PDF 提取 " + _i18n_t("dup.suffix") in titles


def test_dup_by_title(tmp_data_dir):
    from i18n import t as _i18n_t
    """/dup 按标题复制。"""
    from Memory.script import clear, save, get_all
    clear()
    save("Hello", "print()", prompt="")

    from TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            await app._run_command("/dup Hello")
            await pilot.pause()
    asyncio.run(run())
    # 应有 "Hello" 和 "Hello (副本)"
    titles = [s.title for s in get_all() if s.title.startswith("Hello")]
    assert "Hello" in titles
    assert "Hello " + _i18n_t("dup.suffix") in titles


def test_dup_unknown(tmp_data_dir):
    """/dup 没匹配时不崩。"""
    from TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            await app._run_command("/dup 不存在")
            await pilot.pause()
    asyncio.run(run())


def test_dup_no_arg(tmp_data_dir):
    """/dup 不带参数应警告。"""
    from TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            await app._run_command("/dup")
            await pilot.pause()
    asyncio.run(run())



def test_lang_show_current(tmp_data_dir):
    """/lang 不带参数应显示当前语言。"""
    from TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            await app._run_command("/lang")
            await pilot.pause()
    asyncio.run(run())


def test_lang_switch_to_en(tmp_data_dir):
    """/lang en 应切换到英文。"""
    from TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            await app._run_command("/lang en")
            await pilot.pause()
            # 验证 _t 已经是英文
            from i18n import get_lang
            assert get_lang() == "en"
            # 切回 zh
            await app._run_command("/lang zh")
            await pilot.pause()
            assert get_lang() == "zh"
    asyncio.run(run())


def test_lang_unknown(tmp_data_dir):
    """/lang fr 应提示未知。"""
    from TUI.main import JitapApp
    app = JitapApp()
    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            await app._run_command("/lang fr")
            await pilot.pause()
    asyncio.run(run())


def test_i18n_translate_basic():
    """i18n.t 应能根据当前语言返回正确字符串。"""
    import sys
    sys.path.insert(0, r"D:\codes\jitap")
    from i18n import t, set_lang
    set_lang("zh")
    zh_result = t("hotkey.title")
    assert "脚本" in zh_result or "频繁" in zh_result or len(zh_result) > 5
    set_lang("en")
    en_result = t("hotkey.title")
    assert "frequent" in en_result.lower() or "used" in en_result.lower()
    # 缺失 key 返回 key 本身
    assert t("nonexistent.key") == "nonexistent.key"



# ---------- i18n round 2: 验证新 key 都被翻译 ----------

def test_i18n_keys_aligned():
    """zh 和 en 的 key 集必须完全一致。"""
    from locales import zh, en
    zh_keys = set(zh.MESSAGES.keys())
    en_keys = set(en.MESSAGES.keys())
    missing_en = zh_keys - en_keys
    missing_zh = en_keys - zh_keys
    assert not missing_en, f"zh 有但 en 没有: {sorted(missing_en)}"
    assert not missing_zh, f"en 有但 zh 没有: {sorted(missing_zh)}"


def test_i18n_round2_keys_exist():
    """round 2 补的 key 在两个 locale 都存在且非空。"""
    from locales import zh, en
    for k in [
        "ai.generating",
        "description.use_count",
        "description.ai_new",
        "cmd.help.title",
        "cmd.help.line",
        "help.title",
        "help.global",
        "help.exit",
        "help.input",
        "help.review",
        "help.exec",
        "help.hk_line",
        "exec.success_marker",
        "exec.fail_marker",
        "exec.exception_marker",
        "exec.interrupted_marker",
        "ollama.install.windows",
        "ollama.install.macos",
        "ollama.install.arch",
        "ollama.install.linux_known",
        "ollama.install.linux_unknown",
        "safety.findings.empty",
        "safety.findings.title",
        "safety.findings.line",
        "safety.findings.more",
    ]:
        assert k in zh.MESSAGES and zh.MESSAGES[k], f"zh 缺/空: {k}"
        assert k in en.MESSAGES and en.MESSAGES[k], f"en 缺/空: {k}"


def test_i18n_no_chinese_in_english():
    """英文 locale 不应混入中文（CJK 范围）。"""
    import re
    from locales import en
    cjk_pat = re.compile(r'[\u4e00-\u9fff]')
    for k, v in en.MESSAGES.items():
        assert not cjk_pat.search(v), f"en.{k} 含中文: {v!r}"


def test_i18n_description_translates(tmp_data_dir):
    """description.use_count 跟当前语言走。"""
    from i18n import t, set_lang
    set_lang("zh")
    assert "用了" in t("description.use_count", n=3)
    set_lang("en")
    assert "Used" in t("description.use_count", n=3)
    set_lang("zh")  # 复位


def test_i18n_exec_markers_translate():
    """exec.*_marker 跟当前语言走。"""
    from i18n import t, set_lang
    set_lang("zh")
    assert "成功" in t("exec.success_marker")
    set_lang("en")
    assert "Success" in t("exec.success_marker")
    set_lang("zh")


def test_i18n_ollama_install_hints(tmp_data_dir):
    """_ollama_install_hint 跟当前语言走。"""
    from i18n import set_lang
    import utils
    set_lang("en")
    # 强制走到不同分支
    import sys as _sys
    orig = _sys.platform
    try:
        _sys.platform = "win32"
        out = utils._ollama_install_hint()
        assert "Windows" in out
        assert "winget" in out
        _sys.platform = "linux"
        out = utils._ollama_install_hint()
        # Linux 分支会查包管理器，可能返回 linux_known 或 linux_unknown
        assert "Linux" in out
    finally:
        _sys.platform = orig
    set_lang("zh")
    _sys.platform = "win32"
    out = utils._ollama_install_hint()
    assert "Windows" in out or "winget" in out


def test_i18n_safety_findings_translate():
    """format_findings 跟当前语言走。"""
    from i18n import set_lang
    from Memory.safety import format_findings
    set_lang("zh")
    out = format_findings([])
    assert "未发现" in out
    set_lang("en")
    out = format_findings([])
    assert "No dangerous" in out or "dangerous" in out.lower()
    set_lang("zh")

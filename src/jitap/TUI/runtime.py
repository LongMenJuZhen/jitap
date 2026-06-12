"""
TUI 运行时操作（执行 / 保存 / 编辑 / 生成 / exec log）。

所有函数接 `app: "JitapApp"` 第一个参数。主类里同名方法只是一行委托
（保留 API / 测试兼容性）。
"""

from __future__ import annotations

import asyncio
import os
import subprocess
import tempfile
from typing import TYPE_CHECKING, Any

from jitap.i18n import t as _t
from textual.widgets import Static

if TYPE_CHECKING:
    from jitap.TUI.main import JitapApp


def _schedule(coro: Any) -> None:
    """asyncio.create_task 的轻量封装。"""
    asyncio.create_task(coro)


# ======================== AI 生成 ========================

async def generate_new_script(app: "JitapApp", query: str) -> None:
    """AI 写新脚本入口。结构化协议由 Agent 端产出（tool_use），这里按
    TAG_* 标签 dispatch，**不再做任何 buffer 清理 / 去围栏**。
    """
    if not query.strip():
        app._to_input()
        return

    app.log(f"[TUI] _generate_new_script start: {query!r}")
    from jitap.TUI.main import Phase
    app.phase = Phase.REVIEW
    app.query_one("#code-content", Static).update("")
    app.notify(_t("ai.generating"), timeout=3)

    agent = app._get_agent()
    app.log(f"[TUI] agent ready={agent is not None} model={getattr(agent, 'model', '?')}")

    from jitap.Agent.main import (
        TAG_CODE, TAG_HOTKEY, TAG_LIB_CONTEXT, TAG_THINKING, TAG_THINKING_START, TAG_TITLE,
    )
    code = ""
    suggested_hotkey = ""
    try:
        async for chunk in agent.generate_script(query):
            if chunk.startswith(TAG_LIB_CONTEXT):
                app.log(f"[TUI] lib: {chunk[len(TAG_LIB_CONTEXT):].strip()}")
            elif chunk.startswith(TAG_THINKING_START):
                pass
            elif chunk.startswith(TAG_THINKING):
                app.log(f"[TUI] think: {chunk[len(TAG_THINKING):]!r}")
            elif chunk.startswith(TAG_TITLE):
                # title 字段暂不在 TUI 侧展示；落库时 Agent 已用上
                pass
            elif chunk.startswith(TAG_HOTKEY):
                suggested_hotkey = chunk[len(TAG_HOTKEY):].rstrip("\n").strip()
            elif chunk.startswith(TAG_CODE):
                code = chunk[len(TAG_CODE):]
                app._stream_code(code)
            else:
                app.log(f"[TUI] unknown chunk: {chunk!r}")
            await asyncio.sleep(0)
    except Exception as e:
        app.log(f"[TUI] _generate_new_script FAILED: {type(e).__name__}: {e}")
        app.notify(_t("ai.fail", err=e), severity="error", timeout=5)
        app._to_input()
        return

    if not code:
        app.notify(_t("ai.empty"), severity="error", timeout=4)
        app._to_input()
        return

    # AI 生成的脚本默认自动落库。
    app._persist_new_script(query, code, suggested_hotkey)


# ======================== 执行 / 中断 ========================

async def run_script(app: "JitapApp") -> None:
    """执行脚本 → EXEC 阶段。is_new=True 时先 ensure_persisted。

    解释器选择：
    1. 脚本有 PEP 723 dependencies → 自动建/复用 venv 装包，venv python 跑
    2. 否则 → sys.executable（跟 TUI 同 venv）
    """
    if app.selected_script is None:
        return

    if app.selected_script.is_new and not await ensure_persisted(app):
        return

    from jitap.TUI.main import Phase
    app.phase = Phase.EXEC
    app.code_folded = True

    log_widget = app.query_one("#exec-log", Static)
    log_widget.update(f"[yellow]{_t('exec.running')}[/yellow]")

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".py", delete=False, encoding="utf-8"
    ) as f:
        f.write(app.selected_script.code)
        tmp_path = f.name

    if app.selected_script.script_id:
        try:
            from jitap.Memory.script import increment_use
            increment_use(app.selected_script.script_id)
        except Exception:
            pass

    # 选解释器（PEP 723 自动装）
    try:
        python, prep_msg = await _select_python_interpreter(app, app.selected_script.code)
    except Exception as e:
        log_widget.update(f"[bold red]{_t('exec.exception_marker', err=e)}[/bold red]")
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        return
    if prep_msg:
        log_widget.update(f"[yellow]{_t('exec.running')}[/yellow]\n[dim]{prep_msg}[/dim]")

    out_text = ""
    err_text = ""
    proc = None
    try:
        proc = await asyncio.create_subprocess_exec(
            python, tmp_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        app._running_proc = proc
        try:
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=30
            )
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            log_widget.update(f"[bold red]{_t('exec.timeout')}[/bold red]")
            return
        finally:
            app._running_proc = None

        out_text = decode_output(stdout)
        err_text = decode_output(stderr)

        from jitap.TUI.main import _summarize_output
        if proc.returncode == 0:
            output = out_text or _t("exec.no_output")
            summary = _summarize_output(out_text, err_text, proc.returncode)
            log_widget.update(
                f"[bold green]{_t('exec.success_marker')}[/bold green]\n{output}\n\n[dim]{summary}[/dim]"
            )
        else:
            err = err_text or _t("exec.unknown_error")
            summary = _summarize_output(out_text, err_text, proc.returncode)
            log_widget.update(
                f"[bold red]{_t('exec.fail_marker', code=proc.returncode)}[/bold red]\n{err}\n\n[dim]{summary}[/dim]"
            )
    except Exception as e:
        log_widget.update(f"[bold red]{_t('exec.exception_marker', err=e)}[/bold red]")
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        save_exec_log(app, app.selected_script, out_text, err_text, proc.returncode if proc else -1)


async def _select_python_interpreter(app: "JitapApp", code: str) -> tuple[str, str]:
    """根据脚本的 PEP 723 metadata 选解释器。

    返回 (python 路径, 准备阶段的提示信息)。提示信息用于 UI 显示「正在装 xxx」。
    """
    from jitap.Memory.pep723 import parse_pep723
    meta = parse_pep723(code)
    if meta is None or not meta.dependencies:
        # 没 metadata 块或没 dependencies → 用 TUI 自己的解释器
        import sys as _sys
        return _sys.executable, ""

    deps = meta.dependencies
    from jitap.Memory.runtime_venv import ensure_venv, venv_path_for
    info = venv_path_for(deps, meta.requires_python)
    prep_msg = ""
    if info.needs_install:
        prep_msg = _t(
            "exec.installing_deps",
            n=len(deps),
            py=info.path.name,
        )
        # 装包是 IO 重活，丢线程池防 TUI 卡死
        from jitap.TUI.main import _schedule
        app.notify(prep_msg, timeout=2)
        await ensure_venv(deps, meta.requires_python)
    return str(info.python), prep_msg


async def abort_running(app: "JitapApp") -> None:
    """中断正在执行的子进程。"""
    proc = app._running_proc
    if proc is None or proc.returncode is not None:
        app.notify(_t("exec.not_running"), timeout=2)
        return
    try:
        proc.kill()
        await proc.wait()
        app.query_one("#exec-log", Static).update(
            f"[bold yellow]{_t('exec.interrupted_marker')}[/bold yellow]"
        )
        app.notify(_t("exec.aborted"), timeout=2)
    except Exception as e:
        app.notify(_t("exec.abort_fail", err=e), severity="error", timeout=3)


# ======================== 编辑 ========================

def edit_script(app: "JitapApp") -> None:
    """打开系统编辑器修改脚本（$EDITOR 或 notepad）。"""
    if app.selected_script is None:
        return
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".py", delete=False, encoding="utf-8"
    ) as f:
        f.write(app.selected_script.code)
        tmp_path = f.name
    editor = os.environ.get("EDITOR") or ("notepad" if os.name == "nt" else "nano")
    subprocess.Popen([editor, tmp_path], shell=False)
    app.notify(_t("edit.opened"), timeout=3)


# ======================== 持久化 ========================

def persist_new_script(app: "JitapApp", query: str, code: str, suggested_hotkey: str) -> None:
    """把 AI 刚生成的脚本落库（默认自动落库）。失败时降级 is_new=True。"""
    try:
        from jitap.Memory.script import save
        title = query[:20] + ("..." if len(query) > 20 else "")
        saved = save(
            title=title or _t("common.unnamed"),
            code=code,
            prompt=query,
            suggested_hotkey=suggested_hotkey,
        )
        apply_saved_to_selection(app, saved, code, suggested_hotkey)
    except Exception as e:
        app.log(f"[TUI] auto-save failed: {type(e).__name__}: {e}")
        from jitap.Agent.main import ScriptResult
        app.selected_script = ScriptResult(
            title=_t("ai.new_title", q=query[:20] + ('...' if len(query) > 20 else '')),
            code=code,
            description=_t("description.ai_new", query=query),
            is_new=True,
            suggested_hotkey=suggested_hotkey,
        )


def apply_saved_to_selection(app: "JitapApp", saved: Any, code: str, suggested_hotkey: str) -> None:
    """用 save() 返回的 Script 同步 selected_script 到「已持久化」状态。"""
    from jitap.Agent.main import ScriptResult
    app.selected_script = ScriptResult(
        title=saved.title,
        code=code,
        prompt=saved.prompt,
        description=_t("description.use_count", n=saved.use_count),
        script_id=saved.script_id,
        hotkey=saved.hotkey,
        favorited=saved.favorited,
        use_count=saved.use_count,
        suggested_hotkey=suggested_hotkey,
        is_new=False,
    )
    app._render_code(app.selected_script)


async def ensure_persisted(app: "JitapApp") -> bool:
    """确保当前 selected_script 已落库。True=已持久化，False=仍 is_new。"""
    s = app.selected_script
    if s is None or not s.is_new:
        return s is not None
    try:
        from jitap.Memory.script import save
        title = s.title
        for prefix in (_t("ai.title_prefix_new"), _t("ai.title_prefix_robot"), _t("ai.title_prefix_ai")):
            if title.startswith(prefix):
                title = title[len(prefix):].strip()
                break
        saved = save(
            title=title or _t("common.unnamed"),
            code=s.code,
            prompt=app._last_query or s.description,
            suggested_hotkey=s.suggested_hotkey,
        )
        apply_saved_to_selection(app, saved, s.code, s.suggested_hotkey)
        return True
    except Exception as e:
        app.notify(_t("save.fail", err=e), severity="error", timeout=3)
        return False


async def save_to_history(app: "JitapApp") -> None:
    """手动保存入口。AI 脚本默认已落库，这里通常是「已在历史中」提示。"""
    if app.selected_script is None or not app.selected_script.is_new:
        app.notify(_t("save.already"), timeout=2)
        return
    if await ensure_persisted(app):
        app.notify(
            _t("save.done", title=app.selected_script.title), timeout=3
        )


# ======================== exec log ========================

def save_exec_log(
    app: "JitapApp",
    script: Any,
    out_text: str,
    err_text: str,
    returncode: int,
) -> None:
    """把执行结果落到用户数据目录下的 exec.log。自动轮转。"""
    try:
        from jitap.Memory.settings import get_paths
        log_path = get_paths().data_dir / "exec.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        # 写前：size 兜底（>1MB 直接 rotate）
        if log_path.exists() and log_path.stat().st_size > 1_048_576:
            rotate_exec_log(log_path)
        with open(log_path, "a", encoding="utf-8") as f:
            f.write((_t("log.entry.title", title=script.title) if script else _t("log.entry.title_missing")) + chr(10))
            if script and script.hotkey:
                f.write(_t("log.entry.hotkey", hk=script.hotkey) + chr(10))
            f.write(f"returncode: {returncode}\n")
            if out_text:
                f.write("--- stdout ---\n")
                f.write(out_text)
            if err_text:
                f.write("\n--- stderr ---\n")
                f.write(err_text)
            f.write("\n")
        # 写后：行数兜底（>3000 行也 rotate）
        try:
            line_count = sum(1 for _ in open(log_path, "r", encoding="utf-8", errors="replace"))
            if line_count > 3000:
                rotate_exec_log(log_path, keep=3)
        except Exception:
            pass
    except Exception as e:
        try:
            app.notify(_t("exec.log.fail", err=e), severity="warning", timeout=2)
        except Exception:
            pass


def rotate_exec_log(log_path: Any, keep: int = 3) -> None:
    """exec.log 超 1MB 时轮转：当前 → .log.1，老的依次 .log.2 / .log.3。"""
    try:
        oldest = log_path.with_suffix(f".log.{keep}")
        if oldest.exists():
            oldest.unlink()
        for i in range(keep - 1, 0, -1):
            src = log_path.with_suffix(f".log.{i}")
            dst = log_path.with_suffix(f".log.{i + 1}")
            if src.exists():
                src.rename(dst)
        log_path.rename(log_path.with_suffix(".log.1"))
    except Exception:
        pass


def decode_output(data: bytes) -> str:
    """多编码尝试解码子进程输出。"""
    for enc in ("utf-8", "gbk", "gb2312", "cp1252"):
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", errors="replace")

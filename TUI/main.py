"""
jitap TUI — 用 Textual 构建的命令行交互界面。

状态机：
    INPUT  →(选脚本/生成)→  REVIEW  →(执行)→  EXEC
     ↑                    ↑(ESC)           ↑(ESC)
     └────(ESC/Ctrl+Q)────┘                └(O键展开代码)

布局（从上到下）：
    ┌─────────────────────────┐
    │  代码预览 / 执行日志      │  ← 主要内容区
    ├─────────────────────────┤
    │  候选列表（输入时弹出）    │
    ├─────────────────────────┤
    │  输入框                  │
    ├─────────────────────────┤
    │  操作按钮 + 快捷键提示     │  ← 底部
    └─────────────────────────┘
"""

from __future__ import annotations

import asyncio
import os
import subprocess
import tempfile
from enum import Enum, auto
from typing import cast

from rich.panel import Panel
from rich.syntax import Syntax

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.reactive import reactive
from textual.widgets import Button, Input, Label, ListItem, ListView, Static

from Agent.main import Agent, ScriptResult


def _summarize_output(stdout: str, stderr: str, returncode: int) -> str:
    """把执行结果总结成 1-2 句话。"""
    parts = []
    if returncode == 0:
        last = [l for l in (stdout or "").strip().splitlines() if l.strip()]
        if last:
            parts.append(f"✅ 成功。最后输出：「{last[-1][:120]}」")
        else:
            parts.append("✅ 成功（无输出）")
    else:
        err = [l for l in (stderr or "").strip().splitlines() if l.strip()]
        if err:
            parts.append(f"❌ 失败（exit {returncode}）。错误：「{err[-1][:120]}」")
        else:
            parts.append(f"❌ 失败（exit {returncode}）")
    blob = (stdout or "") + (stderr or "")
    if "DeprecationWarning" in blob or "FutureWarning" in blob:
        parts.append("⚠️  有 deprecation warning")
    if "Traceback" in blob:
        parts.append("🐛 检测到 Python traceback")
    return "\n".join(parts)


class Phase(Enum):
    """TUI 的三个阶段。"""
    INPUT = auto()    # 输入指令
    REVIEW = auto()   # 审阅脚本
    EXEC = auto()     # 查看执行结果


class JitapApp(App):
    """jitap 主应用。"""

    CSS = """
    Screen { align: center middle; }

    #main-container {
        width: 95%;
        height: 95%;
        border: solid green;
        padding: 1;
    }

    /* ===== 顶部：代码预览区 ===== */
    #code-panel {
        height: 1fr;
        border: solid #333;
    }

    #code-panel.folded {
        display: none;
    }

    #code-content {
        height: auto;
        min-height: 3;
    }

    /* ===== 执行日志区 ===== */
    #exec-panel {
        height: 1fr;
        border: solid #333;
    }

    #exec-panel.hidden {
        display: none;
    }

    #exec-log {
        height: auto;
    }

    /* ===== 候选列表 ===== */
    #candidate-list {
        height: auto;
        max-height: 12;
        border: solid #444;
        margin: 1 0;
    }

    #candidate-list.hidden {
        display: none;
    }

    ListItem {
        padding: 0 1;
        height: auto;
    }

    ListItem > Label {
        width: 100%;
    }

    ListItem.--highlight {
        background: #004400;
    }

    /* ===== 输入框 ===== */
    #input-box {
        height: auto;
        margin: 0 0 1 0;
    }

    #input-box.hidden {
        display: none;
    }

    #command-input {
        width: 100%;
    }

    /* ===== 操作按钮栏 ===== */
    #action-bar {
        height: auto;
        align: center middle;
    }

    #action-bar.hidden {
        display: none;
    }

    Button {
        margin: 0 1;
        width: 18;
    }

    /* ===== 快捷键提示 ===== */
    #hint-bar {
        height: auto;
        align: center middle;
        color: #888;
        text-style: dim;
    }
    """

    # ---- 状态 ----
    phase: reactive[Phase] = reactive(Phase.INPUT)
    query: reactive[str] = reactive("")
    candidates: reactive[list[ScriptResult]] = reactive([])
    show_candidates: reactive[bool] = reactive(False)
    code_folded: reactive[bool] = reactive(False)

    selected_script: ScriptResult | None = None
    _last_query: str = ""
    _exit_confirm: bool = False      # Ctrl+Q 第一次按下标记
    _exec_buffer: str = ""           # 执行日志缓存

    def __init__(self) -> None:
        super().__init__()
        self.agent = Agent()

    def compose(self) -> ComposeResult:
        with Vertical(id="main-container"):
            # ---- 顶部：代码预览（可折叠） ----
            with VerticalScroll(id="code-panel"):
                yield Static(id="code-content")

            # ---- 执行日志（EXEC 阶段显示） ----
            with VerticalScroll(id="exec-panel"):
                yield Static(id="exec-log")

            # ---- 候选列表（输入时弹出） ----
            yield ListView(id="candidate-list")

            # ---- 输入框 ----
            with Horizontal(id="input-box"):
                yield Input(
                    placeholder="输入你想让 AI 帮你做的事，然后按 ↑ 选择候选...",
                    id="command-input",
                )

            # ---- 操作按钮 ----
            with Horizontal(id="action-bar"):
                yield Button("✅ 执行 [Y]", id="btn-run", variant="success")
                yield Button("✏️ 编辑 [E]", id="btn-edit")

            # ---- 快捷键提示（始终显示） ----
            yield Static(
                "输入: ↑选候选  Enter确认  ESC清空  |  审阅: Y执行  E编辑  ESC返回  |  执行: ESC返回  O展开代码  |  全局: Ctrl+Q退出",
                id="hint-bar",
            )

    # ======================== 状态变化 ========================

    def watch_phase(self, phase: Phase) -> None:
        """阶段切换时更新 UI 可见性。"""
        # INPUT: 显示输入框，隐藏按钮，显示代码区，隐藏日志
        if phase is Phase.INPUT:
            self.query_one("#input-box", Horizontal).remove_class("hidden")
            self.query_one("#action-bar", Horizontal).add_class("hidden")
            self.query_one("#code-panel", VerticalScroll).remove_class("folded")
            self.query_one("#exec-panel", VerticalScroll).add_class("hidden")
            self.code_folded = False
            inp = self.query_one("#command-input", Input)
            inp.focus()

        # REVIEW: 隐藏输入框，显示按钮，显示代码区，隐藏日志
        elif phase is Phase.REVIEW:
            self.query_one("#input-box", Horizontal).add_class("hidden")
            self.query_one("#action-bar", Horizontal).remove_class("hidden")
            self.query_one("#code-panel", VerticalScroll).remove_class("folded")
            self.query_one("#exec-panel", VerticalScroll).add_class("hidden")
            self.code_folded = False

        # EXEC: 隐藏输入框，隐藏按钮，代码区按 code_folded 决定，显示日志
        elif phase is Phase.EXEC:
            self.query_one("#input-box", Horizontal).add_class("hidden")
            self.query_one("#action-bar", Horizontal).add_class("hidden")
            self.query_one("#exec-panel", VerticalScroll).remove_class("hidden")
            # 代码区是否折叠由 code_folded 控制
            self._sync_code_fold()

    def watch_code_folded(self, folded: bool) -> None:
        """代码折叠状态变化。"""
        self._sync_code_fold()

    def _sync_code_fold(self) -> None:
        panel = self.query_one("#code-panel", VerticalScroll)
        if self.code_folded:
            panel.add_class("folded")
        else:
            panel.remove_class("folded")

    def watch_query(self, query: str) -> None:
        if not query.strip():
            self.candidates = []
            self.show_candidates = False
            return
        self.candidates = self.agent.search_history(query)
        self.show_candidates = True

    def watch_candidates(self, candidates: list[ScriptResult]) -> None:
        list_view = self.query_one("#candidate-list", ListView)
        list_view.clear()
        for script in candidates[:5]:
            label = f"📜 {script.title}  │  {script.description[:35]}"
            list_view.append(ListItem(Label(label)))
        list_view.append(ListItem(Label("🤖 叫 AI 写个新的...")))
        if list_view.children:
            list_view.index = 0

    def watch_show_candidates(self, show: bool) -> None:
        self.query_one("#candidate-list", ListView).set_class(not show, "hidden")

    # ======================== 渲染 ========================

    def _render_code(self, script: ScriptResult) -> None:
        syntax = Syntax(
            script.code,
            "python",
            theme="monokai",
            line_numbers=True,
        )
        panel = Panel(
            syntax,
            title=f"[bold]{script.title}[/bold]",
            border_style="green" if script.is_new else "blue",
        )
        self.query_one("#code-content", Static).update(panel)

    def _stream_code(self, buffer: str) -> None:
        syntax = Syntax(buffer, "python", theme="monokai", line_numbers=True)
        self.query_one("#code-content", Static).update(syntax)
        # 自动滚动到底
        scroll = self.query_one("#code-panel", VerticalScroll)
        scroll.scroll_end(animate=False)

    # ======================== 事件处理 ========================

    def on_input_changed(self, event: Input.Changed) -> None:
        self.query = event.value
        self._last_query = event.value
        self._exit_confirm = False  # 输入内容变化时取消退出确认

    def on_key(self, event) -> None:
        # -- Ctrl+Q：两次退出 --
        if event.key == "ctrl+q":
            if self.phase is not Phase.INPUT:
                # 非输入阶段：Ctrl+Q 回到 INPUT
                self._to_input()
                event.stop()
                return
            if not self._exit_confirm:
                self._exit_confirm = True
                self.notify("再按一次 Ctrl+Q 退出", severity="warning", timeout=2)
                event.stop()
                return
            # 第二次：真正退出
            self.exit()
            return

        # -- INPUT 阶段 --
        if self.phase is Phase.INPUT:
            if not self.show_candidates:
                return
            list_view = self.query_one("#candidate-list", ListView)
            # 候选列表在输入框上面，按上箭头进入
            if event.key == "up":
                list_view.action_cursor_down()
                event.stop()
            elif event.key == "down":
                list_view.action_cursor_up()
                event.stop()
            elif event.key == "enter":
                self._confirm_selection()
                event.stop()
            elif event.key == "escape":
                self._to_input()  # 清空一切
                event.stop()
            return

        # -- REVIEW 阶段 --
        if self.phase is Phase.REVIEW:
            if event.key == "y":
                asyncio.create_task(self._action_run())
                event.stop()
            elif event.key == "e":
                self._action_edit()
                event.stop()
            elif event.key == "escape":
                self._to_input()
                event.stop()
            return

        # -- EXEC 阶段 --
        if self.phase is Phase.EXEC:
            if event.key == "escape":
                self.phase = Phase.REVIEW
                event.stop()
            elif event.key == "o":
                self.code_folded = not self.code_folded
                event.stop()
            return

    def _confirm_selection(self) -> None:
        """确认当前高亮的候选项。"""
        list_view = cast(ListView, self.query_one("#candidate-list", ListView))
        idx = list_view.index
        if idx is None or idx < 0:
            return

        # 先保存脚本，再清空 query（清空 query 会触发 candidates 重置）
        if idx == len(self.candidates):  # 最后一个 = 叫 AI 写新的
            asyncio.create_task(self._generate_new_script(self._last_query))
        else:
            self.selected_script = self.candidates[idx]
            self._render_code(self.selected_script)
            self.phase = Phase.REVIEW

        self.show_candidates = False
        self.query = ""

    async def _generate_new_script(self, query: str) -> None:
        if not query.strip():
            self._to_input()
            return

        self.phase = Phase.REVIEW  # 进入 REVIEW 开始流式显示
        self.query_one("#code-content", Static).update("")

        buffer = ""
        async for chunk in self.agent.generate_script(query):
            buffer += chunk
            self._stream_code(buffer)
            await asyncio.sleep(0)

        self.selected_script = ScriptResult(
            title=f"🤖 新脚本: {query[:20]}{'...' if len(query) > 20 else ''}",
            code=buffer,
            description=f"根据指令「{query}」AI 生成的脚本",
            is_new=True,
        )

    # ======================== 按钮事件 ========================

    def on_button_pressed(self, event: Button.Pressed) -> None:
        btn_id = event.button.id
        if btn_id == "btn-run":
            asyncio.create_task(self._action_run())
        elif btn_id == "btn-edit":
            self._action_edit()

    async def _action_run(self) -> None:
        """执行脚本，进入 EXEC 阶段，异步不阻塞 UI。"""
        if self.selected_script is None:
            return

        self.phase = Phase.EXEC
        self.code_folded = True  # 默认折叠代码，给日志让空间

        log_widget = self.query_one("#exec-log", Static)
        log_widget.update("[yellow]>>> 正在执行...[/yellow]")

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False, encoding="utf-8"
        ) as f:
            f.write(self.selected_script.code)
            tmp_path = f.name

        try:
            proc = await asyncio.create_subprocess_exec(
                "python", tmp_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout, stderr = await asyncio.wait_for(
                    proc.communicate(), timeout=30
                )
            except asyncio.TimeoutError:
                proc.kill()
                await proc.wait()
                log_widget.update("[bold red]⏱ 执行超时 (>30s)[/bold red]")
                return

            # 修复乱码：先尝试 utf-8，失败用 gbk（Windows 常见）
            out_text = self._decode_output(stdout)
            err_text = self._decode_output(stderr)

            if proc.returncode == 0:
                output = out_text or "（无输出）"
                log_widget.update(f"[bold green]✅ 执行成功[/bold green]\n{output}")
            else:
                err = err_text or "（未知错误）"
                log_widget.update(
                    f"[bold red]❌ 执行失败 (exit {proc.returncode})[/bold red]\n{err}"
                )
        except Exception as e:
            log_widget.update(f"[bold red]💥 执行异常: {e}[/bold red]")
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

    @staticmethod
    def _decode_output(data: bytes) -> str:
        """解码子进程输出，优先 utf-8，fallback gbk。"""
        for enc in ("utf-8", "gbk", "gb2312", "cp1252"):
            try:
                return data.decode(enc)
            except (UnicodeDecodeError, LookupError):
                continue
        return data.decode("utf-8", errors="replace")

    def _action_edit(self) -> None:
        """在系统编辑器中打开脚本。"""
        if self.selected_script is None:
            return
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False, encoding="utf-8"
        ) as f:
            f.write(self.selected_script.code)
            tmp_path = f.name
        editor = os.environ.get("EDITOR") or ("notepad" if os.name == "nt" else "nano")
        subprocess.Popen([editor, tmp_path], shell=False)
        self.notify("✏️ 已在编辑器打开", timeout=3)

    # ======================== 阶段切换 ========================

    def _to_input(self) -> None:
        """回到 INPUT 阶段，清空一切。"""
        self.phase = Phase.INPUT
        self.selected_script = None
        self.query = ""
        self._exit_confirm = False
        self._last_query = ""
        self.code_folded = False

        self.query_one("#code-content", Static).update("")
        self.query_one("#exec-log", Static).update("")

        inp = self.query_one("#command-input", Input)
        inp.value = ""
        inp.focus()


if __name__ == "__main__":
    app = JitapApp()
    app.run()

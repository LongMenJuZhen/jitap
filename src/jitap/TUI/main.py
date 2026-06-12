"""
jitap TUI — 用 Textual 构建的命令行交互界面。

状态机：
    INPUT  →(选脚本/生成)→  REVIEW  →(执行)→  EXEC
     ↑                    ↑(ESC)           ↑(ESC)
     └────(ESC/Ctrl+C)────┘                └(O键展开代码)

布局（从上到下）：
    ┌─────────────────────────┐
    │  代码预览 / 执行日志      │  ← 主要内容区
    ├─────────────────────────┤
    │  候选列表（输入时弹出）    │
    ├─────────────────────────┤
    │  输入框                  │
    ├─────────────────────────┤
    │  状态条 + 操作按钮 + 提示  │  ← 底部
    └─────────────────────────┘

本文件结构（功能分区）：

    辅助函数        _summarize_output / _ask_chat / _ask_chat_stream
    弹窗           HotkeyModal 流程
    状态机         Phase 枚举 + PhaseSwitchMixin
    生命周期        on_mount / _warmup_agent / _warmup_vector_store / _seed_scripts
    状态变化        watch_query / watch_candidates / watch_phase
    渲染           _render_code / 状态条刷新
    事件处理        on_key / on_input_changed / _confirm_selection / 候选/确认
    按钮事件        底部 btn.run/edit/save
    阶段切换        _to_input / _to_review / _to_exec

热键表：Ctrl+C 两次退出（EXEC 阶段是中断）| ↑↓ 选候选 | Enter 确认 | Y/E/S 在 REVIEW | ? 帮助
"""

from __future__ import annotations

import asyncio
import os
import logging
import time
import tempfile
import threading
from enum import Enum, auto
from pathlib import Path
from typing import cast

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.reactive import reactive
from textual.widgets import Button, Input, Label, ListItem, ListView, Static

from jitap.Agent import ScriptResult
# rich 的 Panel/Syntax 只在 _render_code 用 — 放到那里 lazy import，节省 30ms 启动

# Agent 和 ScriptResult 改为 method 内 lazy import（避免启动时拉 anthropic）
from jitap.i18n import set_lang as _set_lang, t as _t
logger = logging.getLogger(__name__)
from jitap.TUI.screens import (
    ConfirmScreen,
    HotkeyModal,
    ScriptsBrowserScreen,
    StatusBar,
    WelcomeModal,
    mark_welcome_shown,
    should_show_welcome,
)



# ======================== 辅助函数 ========================

def _summarize_output(stdout: str, stderr: str, returncode: int) -> str:
        """把执行结果总结成 1-2 句话。"""
        parts = []
        if returncode == 0:
            last = [line for line in (stdout or "").strip().splitlines() if line.strip()]
            if last:
                parts.append(_t("exec.summarize.success", out=last[-1][:120]))
            else:
                parts.append(_t("exec.summarize.success_empty"))
        else:
            err = [line for line in (stderr or "").strip().splitlines() if line.strip()]
            if err:
                parts.append(_t("exec.summarize.fail", code=returncode, err=err[-1][:120]))
            else:
                parts.append(_t("exec.summarize.fail_unknown", code=returncode))
        blob = (stdout or "") + (stderr or "")
        if "DeprecationWarning" in blob or "FutureWarning" in blob:
            parts.append(_t("exec.summarize.deprecation"))
        if "Traceback" in blob:
            parts.append(_t("exec.summarize.traceback"))
        return "\n".join(parts)


def _schedule(coro) -> None:
    """asyncio.create_task 的轻量封装——所有 TUI 内部"fire-and-forget 异步任务"
    统一走这里，便于以后插埋点（日志 / 异常回调 / 串行队列）。
    """
    asyncio.create_task(coro)


class Phase(Enum):
    """TUI 的三个阶段。"""
    INPUT = auto()    # 输入指令
    REVIEW = auto()   # 审阅脚本
    EXEC = auto()     # 查看执行结果


# ======================== 弹窗：Hotkey 建议 ========================



class JitapApp(App):
    """jitap 主应用。"""

    # 覆盖 textual 默认的 Ctrl+Q 退出（priority=True 会绕过 on_key 走 quit 动作）。
    # 我们要的是"Ctrl+C 两次确认"——把所有键盘 binding 关掉，统一走 on_key。
    BINDINGS: list = []

    # 斜杠命令候选数据源：候选栏在 INPUT 阶段打 / 后用这个填充。
    # (主名, [别名], 描述 i18n key)。描述 key 缺失时降级显示主名。
    _COMMANDS: list[tuple[str, tuple[str, ...], str]] = [
        ("/list",     ("ls", "l"),          "cmd.help.list"),
        ("/find",     ("search",),          "cmd.help.find"),
        ("/recent",   (),                   "cmd.help.recent"),
        ("/favorites",("fav", "f", "bm"),   "cmd.help.favorites"),
        ("/top",      (),                   "cmd.help.top"),
        ("/stats",    (),                   "cmd.help.stats"),
        ("/run",      (),                   "cmd.help.run"),
        ("/delete",   ("del",),             "cmd.help.delete"),
        ("/untag",    ("unmark",),          "cmd.help.untag"),
        ("/dup",      ("duplicate", "copy"),"cmd.help.dup"),
        ("/rename",   (),                   "cmd.help.rename"),
        ("/clean",    (),                   "cmd.help.clean"),
        ("/docs",     (),                   "cmd.help.docs"),
        ("/clear",    ("c",),               "cmd.help.clear"),
        ("/seed",     (),                   "cmd.help.seed"),
        ("/history",  ("log",),             "cmd.help.history"),
        ("/version",  ("v",),               "cmd.help.version"),
        ("/about",    ("info",),            "cmd.help.about"),
        ("/theme",    (),                   "cmd.help.theme"),
        ("/diag",     ("diagnose", "check"),"cmd.help.diag"),
        ("/help",     ("?", "h"),           "cmd.help.help"),
    ]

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

    /* ===== 状态栏 ===== */
    #status-bar {
        height: 1;
        color: #aaa;
        text-style: dim;
    }
    """

    # ---- 状态 ----
    phase: reactive[Phase] = reactive(Phase.INPUT)
    query: reactive[str] = reactive("")
    candidates: reactive[list[ScriptResult]] = reactive([])
    # 命令候选：/ 开头时填这个；与 candidates 互斥（同一时刻只有一个非空）。
    command_candidates: reactive[list[str]] = reactive([])
    show_candidates: reactive[bool] = reactive(False)
    code_folded: reactive[bool] = reactive(False)

    selected_script: ScriptResult | None = None
    _last_query: str = ""
    _exit_confirm: bool = False      # Ctrl+C 第一次按下标记
    _exec_buffer: str = ""           # 执行日志缓存
    _agent_ready: bool = False
    _agent_error: str = ""
    _agent_lock: threading.Lock
    _agent: Agent | None
    _hotkey_ask_stopped: bool = False
    _running_proc: asyncio.subprocess.Process | None = None
    _ai_task: asyncio.Task | None = None

    _status: StatusBar

    def __init__(self) -> None:
        super().__init__()
        self._agent_lock = threading.Lock()
        self._agent = None
        self._query_timer = None
        # run_test() 会覆盖为 True，让 _maybe_show_welcome 等不抢占屏幕
        self._is_test_run = False

    def run_test(self, *args, **kwargs):  # type: ignore[override]
        """测试模式覆写：让 _maybe_show_welcome / _ask_hotkeys 知道别抢占屏幕。"""
        self._is_test_run = True
        return super().run_test(*args, **kwargs)

    def _get_agent(self):
        """懒加载 Agent（避免启动时 import anthropic）。线程安全。"""
        if self._agent is None:
            with self._agent_lock:
                if self._agent is None:
                    from jitap.Agent.main import Agent
                    self._agent = Agent()
                    self._agent_ready = True
        return self._agent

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
                    placeholder=_t("input.placeholder"),
                    id="command-input",
                )

            # ---- 操作按钮 ----
            with Horizontal(id="action-bar"):
                yield Button(_t("btn.run"), id="btn-run", variant="success")
                yield Button(_t("btn.edit"), id="btn-edit")
                yield Button(_t("btn.save"), id="btn-save")

            # ---- 状态条 ----
            self._status = StatusBar()
            yield self._status

            # ---- 快捷键提示（始终显示） ----
            yield Static(_t("hint.bar"), id="hint-bar")

    # ======================== 生命周期 ========================

    def _loop_alive(self) -> bool:
        """事件循环是否还活着（避免在退出后调用 call_from_thread 产生 RuntimeWarning）。"""
        loop = getattr(self, "_loop", None)
        return loop is not None and not loop.is_closed()

    def _safe_update_status(self, **kwargs) -> None:
        """线程安全地更新状态栏。事件循环关闭时静默忽略。"""
        if not self._loop_alive():
            return
        try:
            self.call_from_thread(self._status.update_state, **kwargs)
        except (RuntimeError, Exception):
            pass

    def _safe_notify(self, msg: str, **kwargs) -> None:
        if not self._loop_alive():
            return
        try:
            self.call_from_thread(self.notify, msg, **kwargs)
        except (RuntimeError, Exception):
            pass

    def on_mount(self) -> None:
        """App 启动后：根据 cfg.ui_language 切换语言，后台预热 agent，seed 脚本，弹 hotkey 建议。textual启动时自动调用"""

        try:
            from jitap.Memory.settings import get_config
            lang = getattr(get_config(), "ui_language", "zh") or "zh"
            _set_lang(lang)
        except Exception:
            _set_lang("zh")
        self._status.refresh_text()
        # 1) 后台预热 agent（避免阻塞 UI）
        threading.Thread(target=self._warmup_agent, daemon=True).start()
        # 1.5) 后台预热 VectorStore：首次 get_vector_store 会走 4s
        # 左右的 langchain_chroma + OllamaEmbeddings import / chroma 连接。
        # 现在起后台跑，用户首次输入时就不会卡。
        threading.Thread(target=self._warmup_vector_store, daemon=True).start()
        # 2) seed 预制脚本（仅首次）
        self._seed_scripts()
        # 3.5) 同步脚本数到状态条
        self.set_timer(0.1, self._refresh_status_scripts_count)
        # 4) 弹欢迎弹窗（仅首次）
        self.set_timer(0.5, self._maybe_show_welcome)
        # 6) 弹 hotkey 建议（异步，不阻塞首帧）
        self.set_timer(0.3, self._ask_hotkeys)

    def _warmup_agent(self) -> None:
        try:
            _ = self._get_agent()  # 触发构造
            self._agent_ready = True
            self._agent_error = ""
            self._safe_update_status(agent="✓ agent")
        except Exception as e:
            self._agent_error = str(e)
            err_brief = type(e).__name__  # 例如 AttributeError，更利于定位
            # 状态条只显示类型，详情通过 _agent_error 字段保留（/diag 可看）
            self._safe_update_status(agent=f"✗ {err_brief}")
            logger.warning("Agent 预热失败: %s", e)

    def _warmup_vector_store(self) -> None:
        """后台预热 VectorStore：首次 get_vector_store 会走 4s
        左右的重快包 import / OllamaEmbeddings 创建，走在后台线程
        上让首帧立即出现。出错时把消息推给用户 + 状态条立刻显示 ✗，
        避免默默吞掉（用户得等搜索时才发现）。
        """
        try:
            from jitap.Memory.vector_store import get_vector_store
            vs = get_vector_store()
            logger.info("VectorStore warmed: %s", vs.embed_model_name)
        except Exception as e:
            err_brief = type(e).__name__
            self._safe_update_status(agent=f"✗ {err_brief}")
            self._safe_notify(f"[VectorStore] {e}", severity="error", timeout=10)
            logger.warning("VectorStore warmup failed: %s", e)

    def _seed_scripts(self) -> None:
        """延迟后台执行 seed：0.1s 后启动线程，不卡首帧。

        seed 会走 ~9 次 ollama embed （每次 ~0.5-1s），
        合计 5-10s。如果在主事件循环里同步跑，UI 会卡死。

        测试模式（_is_test_run）下仍同步跑，避免串到下一个测试的 clear() 后面。
        """
        if self._is_test_run:
            self.set_timer(0.1, self._do_seed)
        else:
            self.set_timer(0.1, self._kickoff_seed_thread)

    def _kickoff_seed_thread(self) -> None:
        """在事件循环中启动 seed 线程（daemon，不阻塞首帧）。"""
        threading.Thread(target=self._do_seed, daemon=True).start()

    def _do_seed(self) -> None:
        """实际跑 seed。可从主线程（set_timer）或后台线程调用，
        UI 更新全部走 call_from_thread。
        """
        in_bg = threading.current_thread() is not threading.main_thread()
        try:
            from jitap.Memory.script import seed_if_empty, last_seed_error
            from jitap.Memory.seed_scripts import SEED_SCRIPTS
            t0 = time.perf_counter()
            n = seed_if_empty(SEED_SCRIPTS)
            dt = time.perf_counter() - t0
            if n:
                msg = _t("seed.injected", n=n) + f"  ({dt:.1f}s)"
                if in_bg:
                    self._safe_notify(msg, timeout=3)
                    self._refresh_status_scripts_count_bg()
                else:
                    self.notify(msg, timeout=3)
                    self._refresh_status_scripts_count()
            err = last_seed_error()
            if err:
                # n>0 会额外报"embed 不可用"，脚本仍在；
                # n==0 才是完全失败，提示用户检查 ollama。
                if n > 0:
                    wmsg = _t("seed.embed_warn", err=err[:80])
                    sev = "warning"
                    tout = 6
                else:
                    hint = ""
                    if "404" in err or "not found" in err.lower() or "pull" in err.lower():
                        hint = "  " + _t("seed.ollama_hint")
                    wmsg = _t("seed.injected_fail", err=err[:80]) + hint
                    sev = "error"
                    tout = 8
                if in_bg:
                    self._safe_notify(wmsg, severity=sev, timeout=tout)
                else:
                    self.notify(wmsg, severity=sev, timeout=tout)
        except Exception as e:
            fmsg = _t("seed.injected_fail", err=str(e)[:120])
            if in_bg:
                self._safe_notify(fmsg, severity="warning", timeout=5)
            else:
                self.notify(fmsg, severity="warning", timeout=5)

    def _refresh_status_scripts_count_bg(self) -> None:
        """后台线程版本：同 _refresh_status_scripts_count 一致，但
        绕过 threading.Thread 包装，以便在 _do_seed 中复用。
        """
        def _bg() -> None:
            try:
                from jitap.Memory.script import get_all
                n = len(get_all())
                self._safe_update_status(scripts=f"{n} 📚")
            except Exception:
                pass
        threading.Thread(target=_bg, daemon=True).start()

    def _refresh_status_scripts_count(self) -> None:
        """后台线程：拿脚本总数更新到状态栏。"""
        def _bg() -> None:
            try:
                from jitap.Memory.script import get_all
                n = len(get_all())
                self._safe_update_status(scripts=f"{n} 📚")
            except Exception:
                pass
        import threading
        threading.Thread(target=_bg, daemon=True).start()

    def _maybe_show_welcome(self) -> None:
        """首次启动弹欢迎弹窗。

        测试模式（pilot / run_test）下不弹，避免抢占屏幕、影响 /confirm 之类测试。
        标记仍然写：run_test 不是真实使用路径。
        """
        if self._is_test_run:
            # 不弹、也不写标记（重置 conftest 会清）
            return
        if not should_show_welcome():
            return
        mark_welcome_shown()
        self.push_screen(WelcomeModal())

    def _ask_hotkeys(self) -> None:
        """弹第一个 hotkey 建议（若没有就什么都不做）。

        优先级：
        1. 有 AI 建议且未注册的脚本（语义最准）—— get_suggested_hotkey_pending
        2. 用过足够多次但还没 hotkey 的脚本（fallback）—— get_hotkey_candidates
        """
        if self._hotkey_ask_stopped:
            return
        try:
            from jitap.Memory.script import get_suggested_hotkey_pending, get_hotkey_candidates
            # 优先 AI 建议的
            candidates = get_suggested_hotkey_pending(threshold=3)
            # 拼上启发式候选（去重——避免同一条弹两次）
            seen = {s.script_id for s in candidates}
            for s in get_hotkey_candidates(threshold=3):
                if s.script_id not in seen:
                    candidates.append(s)
        except Exception:
            return
        if not candidates:
            return
        self._push_next_hotkey_modal(candidates, 0)

    def _push_next_hotkey_modal(self, candidates: list, idx: int) -> None:
        if idx >= len(candidates):
            return
        s = candidates[idx]
        # AI 建议优先；空再启发式
        if s.suggested_hotkey:
            proposed = s.suggested_hotkey
            ai_suggested = True
        else:
            from jitap.Memory.script import propose_hotkey
            proposed = propose_hotkey(s.title)
            ai_suggested = False

        # probe 一下建议 hotkey 是否冲突，决定 modal 走冲突态
        conflict_taken_by = None
        suffix_suggestion = ""
        from jitap.Memory.script import probe_hotkey, suggest_suffix_hotkey, get_by_hotkey
        taken = probe_hotkey(proposed)
        if taken is not None and taken.script_id != s.script_id:
            conflict_taken_by = taken
            suffix = suggest_suffix_hotkey(proposed)
            if suffix:
                suffix_suggestion = suffix

        modal = HotkeyModal(
            s.title,
            s.use_count,
            proposed,
            conflict_taken_by=conflict_taken_by,
            suffix_suggestion=suffix_suggestion,
            ai_suggested=ai_suggested,
        )

        def _on_result(result: str | None) -> None:
            if result is None:
                # 用户中止本次会话
                self._hotkey_ask_stopped = True
                return
            if result:
                # 用户确认了快捷键（modal 已处理好冲突 / 后缀）
                try:
                    from jitap.Memory.script import set_hotkey, probe_hotkey
                    # 二次 probe 防 race：modal 关闭期间可能别的脚本抢了
                    taken = probe_hotkey(result)
                    if taken is not None and taken.script_id != s.script_id:
                        # 还是冲突 —— 让程序提个后缀
                        from jitap.Memory.script import suggest_suffix_hotkey
                        alt = suggest_suffix_hotkey(taken.hotkey or result)
                        if alt:
                            self.notify(
                                _t(
                                    "hotkey.conflict_taken",
                                    hk=result,
                                    title=taken.title,
                                )
                                + f" — {_t('hotkey.suggest_suffix', hk=alt)}",
                                severity="warning",
                                timeout=4,
                            )
                            set_hotkey(s.script_id, alt)
                            self.notify(
                                _t("hotkey.set_ok", title=s.title, hk=alt), timeout=3
                            )
                        else:
                            self.notify(
                                _t("hotkey.conflict_taken", hk=result, title=taken.title),
                                severity="warning",
                                timeout=4,
                            )
                    else:
                        set_hotkey(s.script_id, result)
                        self.notify(
                            _t("hotkey.set_ok", title=s.title, hk=result), timeout=3
                        )
                except Exception as e:
                    self.notify(_t("hotkey.set_fail", err=e), severity="error", timeout=3)
            # 继续下一个
            self._push_next_hotkey_modal(candidates, idx + 1)

        self.push_screen(modal, _on_result)

    # ======================== 状态变化 ========================

    def watch_phase(self, phase: Phase) -> None:
        """阶段切换时更新 UI 可见性。"""
        self._status.update_state(phase=phase.name)
        if phase is Phase.INPUT:
            self.query_one("#input-box", Horizontal).remove_class("hidden")
            self.query_one("#action-bar", Horizontal).add_class("hidden")
            self.query_one("#code-panel", VerticalScroll).remove_class("folded")
            self.query_one("#exec-panel", VerticalScroll).add_class("hidden")
            self.code_folded = False
            inp = self.query_one("#command-input", Input)
            inp.focus()
        elif phase is Phase.REVIEW:
            self.query_one("#input-box", Horizontal).add_class("hidden")
            self.query_one("#action-bar", Horizontal).remove_class("hidden")
            self.query_one("#code-panel", VerticalScroll).remove_class("folded")
            self.query_one("#exec-panel", VerticalScroll).add_class("hidden")
            self.code_folded = False
        elif phase is Phase.EXEC:
            self.query_one("#input-box", Horizontal).add_class("hidden")
            self.query_one("#action-bar", Horizontal).add_class("hidden")
            self.query_one("#exec-panel", VerticalScroll).remove_class("hidden")
            self._sync_code_fold()

    def watch_code_folded(self, folded: bool) -> None:
        self._sync_code_fold()

    def _sync_code_fold(self) -> None:
        panel = self.query_one("#code-panel", VerticalScroll)
        if self.code_folded:
            panel.add_class("folded")
        else:
            panel.remove_class("folded")

    def watch_query(self, query: str) -> None:
        # 防抖：取消上一次的 pending timer，重新延迟 0.15s 再查
        if hasattr(self, "_query_timer") and self._query_timer is not None:
            self._query_timer.stop()
        self._query_timer = self.set_timer(0.15, lambda: self._do_search(query))

    def _do_search(self, query: str) -> None:
        """实际执行搜索（防抖后被调）。/ 开头走命令候选；否则走脚本候选。"""
        q = (query or "").strip()
        if not q:
            self.candidates = []
            self.command_candidates = []
            self.show_candidates = False
            return
        if q.startswith("/"):
            self._do_command_search(q)
            return
        if not self._agent_ready:
            # agent 还没准备好，先空着
            return
        try:
            self.command_candidates = []
            self.candidates = self._get_agent().search_history(q)
            self.show_candidates = True
        except Exception as e:
            self.notify(_t("search.fail", err=e), severity="warning", timeout=3)
            self.candidates = []
            self.show_candidates = False

    def _do_command_search(self, q: str) -> None:
        """按 / 后的前缀匹配命令 + 别名。"""
        # q 形如 "/li" 或 "/" — 抽出"剩余前缀"用来匹配主名/别名。
        prefix = q[1:].lower()
        hits: list[str] = []
        for primary, aliases, _desc_key in self._COMMANDS:
            all_names = (primary[1:],) + tuple(a.lstrip("/") for a in aliases)
            if any(n.startswith(prefix) for n in all_names):
                hits.append(primary)
        self.candidates = []
        self.command_candidates = hits
        self.show_candidates = True

    def watch_candidates(self, candidates: list[ScriptResult]) -> None:
        # 命令候选走自己的 watch；脚本候选才在这里渲染。
        if self.command_candidates:
            return
        self._render_script_candidates(candidates)

    def watch_command_candidates(self, cmds: list[str]) -> None:
        # 脚本候选走 watch_candidates；只有命令分支才在这里渲染。
        if not cmds:
            # 没有命令候选时不要清空 — 脚本候选可能正在显示。
            return
        self._render_command_candidates(cmds)

    def _render_script_candidates(self, candidates: list[ScriptResult]) -> None:
        list_view = self.query_one("#candidate-list", ListView)
        list_view.clear()
        # 顺序：顶部 AI 写新 (index=0)，下面按相关度从高到低排候选。
        # 用户在输入框按 ↑/Tab → 焦点落到"最下面"（index=last），即推荐度最高的脚本。
        list_view.append(ListItem(Label(_t("candidate.ai_new"))))
        for script in candidates[:5]:
            hotkey_badge = f" 🔖[b]{script.hotkey}[/b]" if script.hotkey else ""
            if script.favorited:
                tag = "⭐"
            elif script.use_count >= 3:
                tag = "🔥"
            else:
                tag = "📜"
            label = f"{tag} {script.title}{hotkey_badge}  │  {script.description[:35]}"
            list_view.append(ListItem(Label(label)))
        if list_view.children:
            # 默认光标停在 index=0（AI 写新），符合"按 ↑/Tab 跳到最下"的方向。
            list_view.index = 0

    def _render_command_candidates(self, cmds: list[str]) -> None:
        list_view = self.query_one("#candidate-list", ListView)
        list_view.clear()
        for cmd in cmds:
            desc = self._command_desc(cmd)
            label = f"[b]{cmd}[/b]  │  {desc}"
            list_view.append(ListItem(Label(label)))
        if list_view.children:
            list_view.index = 0  # 第一个 = 输入框 / 后最直接匹配

    @staticmethod
    def _command_desc(cmd: str) -> str:
        """命令 → 描述（i18n 缺 key 时降级显示主名，避免崩溃）。"""
        primary = cmd.split()[0]  # 拿 "/find <词>" 这种带参命令的主名
        for p, _aliases, key in JitapApp._COMMANDS:
            if p == primary:
                try:
                    return _t(key)
                except KeyError:
                    return p
        return primary

    def watch_show_candidates(self, show: bool) -> None:
        self.query_one("#candidate-list", ListView).set_class(not show, "hidden")

    def _input_has_focus(self) -> bool:
        try:
            return self.focused is self.query_one("#command-input", Input)
        except Exception:
            return False

    def _list_has_focus(self) -> bool:
        try:
            return self.focused is self.query_one("#candidate-list", ListView)
        except Exception:
            return False

    # ======================== 渲染 ========================

    def _render_code(self, script: ScriptResult) -> None:
        from rich.panel import Panel
        from rich.syntax import Syntax
        syntax = Syntax(
            script.code,
            "python",
            theme="monokai",
            line_numbers=True,
        )
        title = f"[bold]{script.title}[/bold]"
        if script.hotkey:
            title += f"  🔖 [b]{script.hotkey}[/b]"
        panel = Panel(
            syntax,
            title=title,
            border_style="green" if script.is_new else "blue",
        )
        self.query_one("#code-content", Static).update(panel)

    def _stream_code(self, buffer: str) -> None:
        from rich.syntax import Syntax  # 与 _render_code 一致；_stream_code 也需要
        syntax = Syntax(buffer, "python", theme="monokai", line_numbers=True)
        self.query_one("#code-content", Static).update(syntax)
        scroll = self.query_one("#code-panel", VerticalScroll)
        scroll.scroll_end(animate=False)

    # ======================== 事件处理 ========================

    def on_input_changed(self, event: Input.Changed) -> None:
        self.query = event.value
        self._last_query = event.value
        self._exit_confirm = False

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """输入框按 Enter。

        规约（按用户拍板 2026-06-11）：
        - / 开头：跑那条命令，清空输入。
        - 非 / 开头：不直接做任何事 — 候选栏才是 Enter 的归宿；
          若用户不选候选就回车，提示用 ↑/Tab。
        """
        text = (event.value or "").strip()
        if not text:
            return
        if text.startswith("/"):
            self._last_query = ""
            self.query = ""
            _schedule(self._run_command(text))
            event.stop()
            return
        # 非 / 路径：notify 引导用户用 ↑/Tab。允许 _confirm_selection 拦截，
        # 但不主动触发 AI 写脚本（避免"想搜历史结果回车却把 query 喂给 LLM"）。
        self.notify(_t("input.hint_enter"), timeout=2)
        event.stop()

    def on_key(self, event) -> None:
        # 帮助
        if event.key == "question_mark" and self.phase is Phase.INPUT:
            self._show_help()
            event.stop()
            return

        # Ctrl+L：清空执行日志视图
        if event.key == "ctrl+l":
            try:
                self.query_one("#exec-log", Static).update("")
                self.notify(_t("exec.view_cleared"), timeout=2)
            except Exception:
                pass
            event.stop()
            return

        # Ctrl+C：只在 EXEC 阶段中断脚本。其它阶段不响应（让 Ctrl+Q 走原生命退出）。
        if event.key == "ctrl+c" and self.phase is Phase.EXEC:
            asyncio.create_task(self._abort_running())
            event.stop()
            return

        if self.phase is Phase.INPUT:
            list_view = self.query_one("#candidate-list", ListView)
            if not self.show_candidates:
                return
            # 在 Input 焦点上：↑ / Tab / Down 把焦点送到候选栏"最下面"那条
            # （即推荐度最高——脚本候选 index=last；命令候选 index=last）。
            if event.key in ("up", "tab", "down") and self._input_has_focus():
                if not list_view.children:
                    return
                list_view.index = len(list_view.children) - 1
                list_view.focus()
                event.stop()
                return
            # 在候选栏焦点上：up/down 由 ListView 自身处理方向；
            # enter / tab 走 _confirm_selection；可打印字符追加到输入框。
            if self._list_has_focus():
                if event.key == "enter":
                    self._confirm_selection()
                    event.stop()
                    return
                if event.key == "tab":
                    self._confirm_selection(tab=True)
                    event.stop()
                    return
                if event.key == "escape":
                    self._to_input()
                    event.stop()
                    return
                # 可打印字符（单字符非控制）→ 追加到输入框，焦点送回。
                # 这样候选栏选中时仍能继续打字微调查询。
                ch = event.key
                if len(ch) == 1 and ch.isprintable() and ch not in (" ", "\t"):
                    inp = self.query_one("#command-input", Input)
                    inp.value = inp.value + ch
                    inp.cursor_position = len(inp.value)
                    inp.focus()
                    event.stop()
                    return
                # 其它（方向键、PageUp/Down 等）不 stop，让 ListView 处理
                return
            return

        if self.phase is Phase.REVIEW:
            if event.key == "y":
                _schedule(self._action_run())
                event.stop()
            elif event.key == "e":
                self._action_edit()
                event.stop()
            elif event.key == "s":
                _schedule(self._action_save_to_history())
                event.stop()
            elif event.key == "escape":
                if self._ai_task and not self._ai_task.done():
                    self._ai_task.cancel()
                else:
                    self._to_input()
                event.stop()
            return

        if self.phase is Phase.EXEC:
            if event.key == "escape":
                self.phase = Phase.REVIEW
                event.stop()
            elif event.key == "o":
                self.code_folded = not self.code_folded
                event.stop()
            return



    async def _run_command(self, cmd: str) -> None:
        # 业务实现在 TUI/commands.py，这里只做委托。方法名/参数保持稳定。
        from jitap.TUI.commands import run_command
        await run_command(self, cmd)

    def _show_exec_log(self, tail: int = 30) -> None:
        """显示执行日志的最近 tail 条。"""
        from jitap.Memory.settings import get_paths
        log_path = get_paths().data_dir / "exec.log"
        if not log_path.exists():
            self.notify(_t("history.empty"), timeout=2)
            return
        try:
            text = log_path.read_text(encoding="utf-8")
            chunks = [c.strip() for c in text.split("===") if c.strip()]
            head = chunks[-tail:] if len(chunks) > tail else chunks
            out = "\n".join(f"=== {c}" for c in head)
            self.notify(out, timeout=8)
        except Exception as e:
            self.notify(_t("log.fail", err=e), severity="error", timeout=3)

    def _show_command_help(self) -> None:
        # 整段 help 走 i18n:每行用 {cmd} / {desc} 模板填充
        items = [
            ("/list", _t("cmd.help.list")),
            ("/find <词>", _t("cmd.help.find")),
            ("/recent", _t("cmd.help.recent")),
            ("/favorites", _t("cmd.help.favorites")),
            ("/top", _t("cmd.help.top")),
            ("/stats", _t("cmd.help.stats")),
            ("/run <键>", _t("cmd.help.run")),
            ("/delete <名>", _t("cmd.help.delete")),
            ("/untag <名>", _t("cmd.help.untag")),
            ("/dup <名>", _t("cmd.help.dup")),
            ("/rename <新名>", _t("cmd.help.rename")),
            ("/clean", _t("cmd.help.clean")),
            ("/docs", _t("cmd.help.docs")),
            ("/clear", _t("cmd.help.clear")),
            ("/seed", _t("cmd.help.seed")),
            ("/history", _t("cmd.help.history")),
            ("/version", _t("cmd.help.version")),
            ("/about", _t("cmd.help.about")),
            ("/theme", _t("cmd.help.theme")),
            ("/diag", _t("cmd.help.diag")),
            ("/help", _t("cmd.help.help")),
        ]
        lines = [_t("cmd.help.title")] + [
            _t("cmd.help.line", cmd=cmd, desc=desc) for cmd, desc in items
        ]
        self.notify(chr(10).join(lines), timeout=8)

    def _open_scripts_browser(self) -> None:
        """打开脚本浏览器，选取后回到 REVIEW 阶段。"""
        def _on_result(r: ScriptResult | None) -> None:
            if r is not None:
                self.selected_script = r
                self._render_code(r)
                self.phase = Phase.REVIEW

        self.push_screen(ScriptsBrowserScreen(), _on_result)

    def _show_help(self) -> None:
        """显示快捷键 / hotkey 列表。"""
        lines = [
            _t("help.title"),
            "",
            _t("help.global"),
            "  " + _t("help.exit"),
            "  " + _t("help.interrupt"),
            "  " + _t("help.show"),
            "",
            _t("help.input"),
            "  " + _t("help.updown"),
            "  " + _t("help.enter"),
            "  " + _t("help.esc_input"),
            "",
            _t("help.review"),
            "  " + _t("help.y_run"),
            "  " + _t("help.e_edit"),
            "  " + _t("help.s_save"),
            "  " + _t("help.esc_review"),
            "",
            _t("help.exec"),
            "  " + _t("help.o_fold"),
            "  " + _t("help.esc_exec"),
        ]
        try:
            from jitap.Memory.script import get_all
            scripts = get_all()
            with_hk = [s for s in scripts if s.hotkey]
            if with_hk:
                lines.append("")
                lines.append(_t("help.with_hk_title"))
                for s in with_hk:
                    lines.append(_t("help.hk_line", hk=s.hotkey, title=s.title, n=s.use_count))
        except Exception:
            pass
        self.notify(chr(10).join(lines), timeout=8)


    def _try_complete(self) -> None:
        """尝试补全输入：先匹配快捷键，再匹配标题前缀。"""
        q = self._last_query.strip()
        if not q or q.startswith("/"):
            return
        try:
            from jitap.Memory.script import get_all, get_by_hotkey
            # 1) hotkey 精确匹配
            s = get_by_hotkey(q)
            if s and s.title != q:
                # 填充为标题，但保留快捷键提示
                self.query = s.title
                self.notify(_t("tab.complete_to_hk", title=s.title, hk=s.hotkey), timeout=2)
                return
            # 2) 标题前缀匹配
            for s in get_all():
                if s.title.startswith(q) and len(s.title) > len(q):
                    self.query = s.title
                    self.notify(_t("tab.complete_to_title", title=s.title), timeout=1)
                    return
            self.notify(_t("tab.no_match"), timeout=1)
        except Exception as e:
            self.notify(_t("tab.fail", err=e), severity="warning", timeout=2)

    def _confirm_selection(self, tab: bool = False) -> None:
        """候选栏里按 Enter / Tab。

        tab=False（Enter）：历史脚本 = 直接 run + 自动保存；AI 写新 = 调 AI；命令 = 跑命令。
        tab=True（Tab）：   历史脚本 = 进 REVIEW；AI 写新 = 调 AI；命令 = 跑命令。
        """
        list_view = cast(ListView, self.query_one("#candidate-list", ListView))
        idx = list_view.index
        if idx is None or idx < 0:
            return

        # 命令分支：/ 开头时填充 command_candidates
        if self.command_candidates:
            self._run_command_picked(self.command_candidates[idx])
            return

        # 脚本分支
        q = (self._last_query or "").strip()
        if q.startswith("/"):
            # 命令路径：候选栏若意外残留，回 INPUT
            self.show_candidates = False
            self.query = ""
            return

        # 列表顺序：index=0 = AI 写新，index=1..N = candidates（最相关在前）。
        # Hotkey 一步到位：完全匹配 hotkey 的脚本直接 run（无视 tab/enter）。
        if q and self.candidates:
            for i, c in enumerate(self.candidates):
                if c.hotkey and c.hotkey.lower() == q.lower() and c.script_id:
                    if idx == i + 1:
                        self.selected_script = c
                        self._render_code(self.selected_script)
                        self.phase = Phase.REVIEW
                        self.show_candidates = False
                        self.query = ""
                        self.notify(_t("run.autorun", hk=q, title=c.title), timeout=2)
                        _schedule(self._action_run())
                        return
                    break

        if idx == 0:
            # AI 写新：Tab / Enter 行为一致 — 调 AI 写完进 REVIEW
            asyncio.create_task(self._generate_new_script(self._last_query))
        else:
            sel = self.candidates[idx - 1]
            if tab:
                # Tab：进 REVIEW（可看 / edit / y 才执行）
                self.selected_script = sel
                self._render_code(self.selected_script)
                self.phase = Phase.REVIEW
            else:
                # Enter：直接 run（_action_run 内部合并保存）
                self.selected_script = sel
                self._render_code(self.selected_script)
                self.phase = Phase.EXEC
                _schedule(self._action_run())

        self.show_candidates = False
        self.query = ""

    def _run_command_picked(self, cmd: str) -> None:
        """从候选栏选中某条命令，跑了它。"""
        self.show_candidates = False
        self.query = ""
        self._last_query = ""
        _schedule(self._run_command(cmd))

    async def _generate_new_script(self, query: str) -> None:
        from jitap.TUI.runtime import generate_new_script
        await generate_new_script(self, query)

    # ======================== 按钮事件 ========================

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id
        if bid == "btn-run":
            _schedule(self._action_run())
        elif bid == "btn-edit":
            self._action_edit()
        elif bid == "btn-save":
            _schedule(self._action_save_to_history())

    async def _action_run(self) -> None:
        from jitap.TUI.runtime import run_script
        await run_script(self)

    async def _abort_running(self) -> None:
        from jitap.TUI.runtime import abort_running
        await abort_running(self)

    def _save_exec_log(self, script, out_text: str, err_text: str, returncode: int) -> None:
        from jitap.TUI.runtime import save_exec_log
        save_exec_log(self, script, out_text, err_text, returncode)

    @staticmethod
    def _rotate_exec_log(log_path, keep: int = 3) -> None:
        from jitap.TUI.runtime import rotate_exec_log
        rotate_exec_log(log_path, keep)

    @staticmethod
    def _decode_output(data: bytes) -> str:
        from jitap.TUI.runtime import decode_output
        return decode_output(data)

    def _action_edit(self) -> None:
        from jitap.TUI.runtime import edit_script
        edit_script(self)

    def _persist_new_script(self, query: str, code: str, suggested_hotkey: str) -> None:
        from jitap.TUI.runtime import persist_new_script
        persist_new_script(self, query, code, suggested_hotkey)

    def _apply_saved_to_selection(self, saved, code: str, suggested_hotkey: str) -> None:
        from jitap.TUI.runtime import apply_saved_to_selection
        apply_saved_to_selection(self, saved, code, suggested_hotkey)

    async def _ensure_persisted(self) -> bool:
        from jitap.TUI.runtime import ensure_persisted
        return await ensure_persisted(self)

    async def _action_save_to_history(self) -> None:
        from jitap.TUI.runtime import save_to_history
        await save_to_history(self)

    def _to_input(self) -> None:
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

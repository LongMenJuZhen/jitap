"""
TUI 中的弹窗 / 状态栏组件。

不依赖 JitapApp，可独立导入。
"""

from __future__ import annotations

import asyncio
from typing import Optional

from rich.panel import Panel
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, ListItem, ListView, Static


class HotkeyModal(ModalScreen[Optional[str]]):
    """为使用频繁的脚本建议快捷键。

    返回值约定：
        非空 str: 用户确认以此为快捷键
        "": 用户跳过这一条（下次还会再问）
        None: 用户中止本次会话（ESC 或「以后再说」），不再弹下一个
    """

    BINDINGS = [
        Binding("escape", "cancel", "取消", show=False),
    ]

    DEFAULT_CSS = """
    HotkeyModal {
        align: center middle;
    }
    #hotkey-modal {
        width: 60;
        height: auto;
        border: thick $accent;
        background: $surface;
        padding: 1 2;
    }
    #hotkey-title {
        text-style: bold;
        margin-bottom: 1;
    }
    #hotkey-desc {
        margin-bottom: 1;
        color: $text-muted;
    }
    #hotkey-input {
        margin: 1 0;
    }
    #hotkey-buttons {
        height: auto;
        align: center middle;
    }
    #hotkey-buttons Button {
        margin: 0 1;
    }
    """

    def __init__(self, script_title: str, use_count: int, proposed: str) -> None:
        super().__init__()
        self.script_title = script_title
        self.use_count = use_count
        self.proposed = proposed

    def compose(self) -> ComposeResult:
        with Vertical(id="hotkey-modal"):
            yield Static("💡 脚本使用频繁", id="hotkey-title")
            yield Static(f"「{self.script_title}」已被使用 {self.use_count} 次。为它设置一个快捷键，下次敲几个字母就能直接调用。", id="hotkey-desc")
            yield Static(f"建议：[b]{self.proposed}[/b]（可改）")
            yield Input(value=self.proposed, id="hotkey-input", placeholder="快捷键")
            with Horizontal(id="hotkey-buttons"):
                yield Button("✅ 确认 [Enter]", id="hk-ok", variant="success")
                yield Button("⏭ 跳过", id="hk-skip")
                yield Button("🚪 以后再说", id="hk-later")

    def _safe_update_status(self, **kwargs) -> None:
        """线程安全地更新状态栏。事件循环关闭时静默忽略。"""
        try:
            self.call_from_thread(self._status.update_state, **kwargs)
        except (RuntimeError, Exception):
            pass  # event loop closed or app gone

    def _safe_notify(self, msg: str, **kwargs) -> None:
        try:
            self.call_from_thread(self.notify, msg, **kwargs)
        except (RuntimeError, Exception):
            pass

    def on_mount(self) -> None:
        self.query_one("#hotkey-input", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self._ok()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id
        if bid == "hk-ok":
            self._ok()
        elif bid == "hk-skip":
            self.dismiss("")      # 跳过本条，下次启动还会问
        elif bid == "hk-later":
            self.dismiss(None)    # 中止本次会话

    def _ok(self) -> None:
        v = self.query_one("#hotkey-input", Input).value.strip()
        self.dismiss(v if v else "")

    def action_cancel(self) -> None:
        self.dismiss(None)




# ======================== 脚本浏览器 ========================


class ScriptsBrowserScreen(ModalScreen):
    """浏览所有脚本，可删除 / 收藏 / 改 hotkey。"""

    BINDINGS = [
        Binding("escape", "dismiss", "返回"),
        Binding("d", "delete", "删除"),
        Binding("f", "favorite", "收藏"),
        Binding("h", "hotkey", "快捷键"),
    ]

    DEFAULT_CSS = """
    ScriptsBrowserScreen {
        align: center middle;
    }
    #browser-container {
        width: 90%;
        height: 85%;
        border: thick $accent;
        background: $surface;
        padding: 1 2;
    }
    #browser-title {
        text-style: bold;
        margin-bottom: 1;
    }
    #browser-list {
        height: 1fr;
        margin: 1 0;
    }
    ListItem.--highlight {
        background: #004400;
    }
    #browser-hint {
        color: $text-muted;
        text-style: dim;
    }
    """

    def __init__(self) -> None:
        super().__init__()
        from Memory.script import get_all
        self.scripts: list = get_all()
        self.selected_idx = 0

    def compose(self) -> ComposeResult:
        with Vertical(id="browser-container"):
            yield Static("📚  脚本浏览器", id="browser-title")
            yield ListView(id="browser-list")
            yield Static(
                "Enter: 选  D: 删除  F: 收藏  H: 改快捷键  ESC: 返回",
                id="browser-hint",
            )

    def on_mount(self) -> None:
        self._refresh_list()

    def _refresh_list(self) -> None:
        lv = self.query_one("#browser-list", ListView)
        lv.clear()
        if not self.scripts:
            lv.append(ListItem(Label("（暂无脚本）")))
            return
        for s in self.scripts:
            hotkey = f" 📌[s]{s.hotkey}[/]" if s.hotkey else ""
            fav = "⭐ " if s.favorited else "   "
            last = s.last_used_at.split("T")[0] if s.last_used_at else "—"
            label = (
                f"{fav}{s.title}{hotkey}  "
                f"│ 用了 {s.use_count} 次  │ {last}"
            )
            lv.append(ListItem(Label(label)))
        if self.scripts:
            lv.index = self.selected_idx

    def on_list_view_highlighted(self, event) -> None:
        lv = self.query_one("#browser-list", ListView)
        if lv.index is not None and 0 <= lv.index < len(self.scripts):
            self.selected_idx = lv.index

    def on_list_view_selected(self, event) -> None:
        self._select_current()

    def _select_current(self) -> None:
        if not self.scripts:
            self.dismiss()
            return
        s = self.scripts[self.selected_idx]
        from Agent.main import ScriptResult
        result = ScriptResult(
            title=s.title,
            code=s.code,
            prompt=s.prompt,
            description=f"📊 用了 {s.use_count} 次",
            script_id=s.script_id,
            hotkey=s.hotkey,
            favorited=s.favorited,
            use_count=s.use_count,
        )
        self.dismiss(result)

    def _refresh_from_db(self) -> None:
        from Memory.script import get_all
        self.scripts = get_all()
        self.selected_idx = min(self.selected_idx, max(0, len(self.scripts) - 1))
        self._refresh_list()

    def action_delete(self) -> None:
        if not self.scripts:
            return
        s = self.scripts[self.selected_idx]

        def _on_confirm(yes: bool | None) -> None:
            if yes:
                try:
                    from Memory.script import remove
                    remove(s.script_id)
                    self.notify(f"已删除：{s.title}", timeout=2)
                    self._refresh_from_db()
                except Exception as e:
                    self.notify(f"删除失败：{e}", severity="error", timeout=3)
            else:
                self.notify("已取消删除", timeout=1)

        self.app.push_screen(ConfirmScreen(f"删除「{s.title}」？"), _on_confirm)

    def action_favorite(self) -> None:
        if not self.scripts:
            return
        s = self.scripts[self.selected_idx]
        from Memory.script import toggle_favorite
        new = toggle_favorite(s.script_id)
        if new is None:
            self.notify("操作失败", severity="error", timeout=2)
            return
        self.notify(f"{'⭐ 已收藏' if new else '☆ 取消收藏'}：{s.title}", timeout=1)
        self._refresh_from_db()

    def action_hotkey(self) -> None:
        if not self.scripts:
            return
        s = self.scripts[self.selected_idx]
        from Memory.script import propose_hotkey, get_by_hotkey
        proposed = s.hotkey or propose_hotkey(s.title) or s.title[:2]

        def _on_hotkey(result: str | None) -> None:
            if result is None:
                return  # 取消
            if result == "":
                # 清除
                from Memory.script import set_hotkey
                set_hotkey(s.script_id, "")
                self.notify(f"已清除快捷键：{s.title}", timeout=2)
            else:
                # 检查冲突
                existing = get_by_hotkey(result)
                if existing and existing.script_id != s.script_id:
                    self.notify(
                        f"快捷键 [{result}] 已被「{existing.title}」占用",
                        severity="warning", timeout=3,
                    )
                    return
                from Memory.script import set_hotkey
                set_hotkey(s.script_id, result)
                self.notify(f"已为「{s.title}」设置 [{result}]", timeout=2)
            self._refresh_from_db()

        self.app.push_screen(HotkeyModal(s.title, s.use_count, proposed), _on_hotkey)



class ConfirmScreen(ModalScreen[bool]):
    """简单确认弹窗，Y/Enter = True, N/ESC = False。"""

    BINDINGS = [
        Binding("escape", "dismiss(False)", "取消"),
        Binding("n", "dismiss(False)", "取消"),
    ]

    DEFAULT_CSS = """
    ConfirmScreen {
        align: center middle;
    }
    #confirm-container {
        width: 50;
        height: auto;
        border: thick $warning;
        background: $surface;
        padding: 1 2;
    }
    """

    def __init__(self, message: str) -> None:
        super().__init__()
        self.message = message

    def compose(self) -> ComposeResult:
        with Vertical(id="confirm-container"):
            yield Static(self.message)
            with Horizontal():
                yield Button("✅ 确认", id="cf-yes", variant="success")
                yield Button("❌ 取消", id="cf-no")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "cf-yes")

    def on_key(self, event) -> None:
        if event.key == "y" or event.key == "enter":
            self.dismiss(True)
            event.stop()




# ======================== 状态栏 ========================


class StatusBar(Static):
    """底部状态条：阶段 / agent / ollama。"""

    def __init__(self) -> None:
        super().__init__("", id="status-bar")
        self.phase_text = "INPUT"
        self.agent_text = "⏳ agent"
        self.ollama_text = "… ollama"

    def update_state(
        self,
        phase: str | None = None,
        agent: str | None = None,
        ollama: str | None = None,
    ) -> None:
        if phase is not None:
            self.phase_text = phase
        if agent is not None:
            self.agent_text = agent
        if ollama is not None:
            self.ollama_text = ollama
        self.refresh_text()

    def refresh_text(self) -> None:
        text = f"[{self.phase_text:>7}] │ {self.agent_text:<14} │ {self.ollama_text}"
        self.update(text)


# ======================== 主 App ========================


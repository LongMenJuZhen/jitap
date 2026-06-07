"""
TUI 中的弹窗 / 状态栏组件。

不依赖 JitapApp，可独立导入。
"""

from __future__ import annotations
import datetime
from datetime import datetime

import asyncio
from typing import Optional

from rich.panel import Panel
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from i18n import t as _t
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
            yield Static(_t("hotkey.title"), id="hotkey-title")
            yield Static(_t("hotkey.body", title=self.script_title, count=self.use_count), id="hotkey-desc")
            yield Static(_t("hotkey.suggest", suggested=self.proposed))
            yield Input(value=self.proposed, id="hotkey-input", placeholder=_t("hotkey.placeholder"))
            with Horizontal(id="hotkey-buttons"):
                yield Button(_t("hotkey.ok"), id="hk-ok", variant="success")
                yield Button(_t("hotkey.skip"), id="hk-skip")
                yield Button(_t("hotkey.later"), id="hk-later")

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




# ======================== 欢迎弹窗 ========================


class WelcomeModal(ModalScreen[None]):
    """首次启动欢迎提示。只展示一次（用 <data_dir>/.welcome_shown 标记）。"""

    BINDINGS = [
        Binding("escape", "dismiss", "关闭", show=False),
        Binding("enter", "dismiss", "关闭", show=False),
    ]

    DEFAULT_CSS = """
    WelcomeModal {
        align: center middle;
    }
    #welcome-modal {
        width: 76;
        height: auto;
        border: thick $accent;
        background: $surface;
        padding: 1 2;
    }
    #welcome-title {
        text-style: bold;
        margin-bottom: 1;
    }
    #welcome-body {
        margin-bottom: 1;
    }
    #welcome-body Label {
        margin-bottom: 0;
    }
    #welcome-hint {
        color: $text-muted;
        text-style: dim;
        margin-top: 1;
    }
    """

    def compose(self) -> ComposeResult:
        with Vertical(id="welcome-modal"):
            yield Static(_t("welcome.title"), id="welcome-title")
            with Vertical(id="welcome-body"):
                yield Static(_t("welcome.body1"))
                yield Static("")
                yield Static(_t("welcome.body2"))
                yield Static(_t("welcome.body3"))
                yield Static("")
                yield Static(_t("welcome.shortcuts_title"))
                yield Static(_t("welcome.shortcut_line"))
                yield Static(_t("welcome.shortcut_line2"))
            yield Static(_t("welcome.hint"), id="welcome-hint")
            with Horizontal():
                yield Button(_t("welcome.ok"), id="welcome-ok", variant="success")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "welcome-ok":
            self.dismiss(None)

    def on_key(self, event) -> None:
        if event.key in ("y", "n", "space"):
            self.dismiss(None)
            event.stop()


def should_show_welcome() -> bool:
    """是否应该展示欢迎弹窗。"""
    from Memory.settings import get_paths
    flag = get_paths().data_dir / ".welcome_shown"
    return not flag.exists()


def mark_welcome_shown() -> None:
    """标记欢迎弹窗已展示。"""
    from Memory.settings import get_paths
    flag = get_paths().data_dir / ".welcome_shown"
    try:
        flag.parent.mkdir(parents=True, exist_ok=True)
        flag.write_text(datetime.now().isoformat(), encoding="utf-8")
    except Exception:
        pass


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
            yield Static(_t("browser.title"), id="browser-title")
            yield ListView(id="browser-list")
            yield Static(
                _t("browser.hint"),
                id="browser-hint",
            )

    def on_mount(self) -> None:
        self._refresh_list()

    def _refresh_list(self) -> None:
        lv = self.query_one("#browser-list", ListView)
        lv.clear()
        if not self.scripts:
            lv.append(ListItem(Label(_t("browser.empty"))))
            return
        for s in self.scripts:
            hotkey = f" 📌[s]{s.hotkey}[/]" if s.hotkey else ""
            fav = "⭐ " if s.favorited else "   "
            last = s.last_used_at.split("T")[0] if s.last_used_at else "—"
            label = (
                f"{fav}{s.title}{hotkey}  "
                + _t("browser.line", n=s.use_count, last=last)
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
            description=_t("browser.desc", n=s.use_count),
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
                    self.notify(_t("browser.deleted", title=s.title), timeout=2)
                    self._refresh_from_db()
                except Exception as e:
                    self.notify(_t("browser.delete_fail", err=e), severity="error", timeout=3)
            else:
                self.notify(_t("browser.delete_cancel"), timeout=1)

        self.app.push_screen(ConfirmScreen(_t("browser.delete_confirm", title=s.title)), _on_confirm)

    def action_favorite(self) -> None:
        if not self.scripts:
            return
        s = self.scripts[self.selected_idx]
        from Memory.script import toggle_favorite
        new = toggle_favorite(s.script_id)
        if new is None:
            self.notify(_t("browser.fav_fail"), severity="error", timeout=2)
            return
        star = _t("browser.fav_star_on") if new else _t("browser.fav_star_off")
        self.notify(_t("browser.fav_done", star=star, title=s.title), timeout=1)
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
                self.notify(_t("browser.hk_cleared", title=s.title), timeout=2)
            else:
                # 检查冲突
                existing = get_by_hotkey(result)
                if existing and existing.script_id != s.script_id:
                    self.notify(
                        _t("browser.hk_taken", hk=result, title=existing.title),
                        severity="warning", timeout=3,
                    )
                    return
                from Memory.script import set_hotkey
                set_hotkey(s.script_id, result)
                self.notify(_t("browser.hk_set", title=s.title, hk=result), timeout=2)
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
                yield Button(_t("common.ok"), id="cf-yes", variant="success")
                yield Button(_t("common.no"), id="cf-no")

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
        self.scripts_text = "0 📚"

    def update_scripts_count(self, n: int) -> None:
        """更新脚本数显示。"""
        self.scripts_text = f"{n} 📚"
        self.refresh_text()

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
        text = f"[{self.phase_text:>7}] │ {self.agent_text:<14} │ {self.ollama_text:<22} │ {self.scripts_text}"
        self.update(text)


# ======================== 主 App ========================


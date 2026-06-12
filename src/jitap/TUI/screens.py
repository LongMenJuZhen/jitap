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
from jitap.i18n import t as _t
from textual.widgets import Button, Input, Label, ListItem, ListView, Static


class HotkeyModal(ModalScreen[Optional[str]]):
    """为使用频繁的脚本建议快捷键。

    返回值约定：
        非空 str: 用户确认以此为快捷键
        "": 用户跳过这一条（下次还会再问）
        None: 用户中止本次会话（ESC 或「以后再说」），不再弹下一个

    冲突态：当 `conflict_taken_by: Script` 传入，表示 AI 推荐的 hotkey
    已被这个脚本占用。Modal 切到「冲突态」：
    - 输入框预填 suggested + 数字后缀（probe_hotkey 兜底建议），让用户能一键接受
    - 按钮变成 [覆盖] [换] [跳过]
    - 用户改输入框：实时 probe，冲突时弹 `_conflict_toast` 提示
    - 返回值：同正常态
    """

    BINDINGS = [
        Binding("escape", "cancel", "取消", show=False),
    ]

    DEFAULT_CSS = """
    HotkeyModal {
        align: center middle;
    }
    #hotkey-modal {
        width: 70;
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
    #hotkey-suggest {
        margin-bottom: 1;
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
    #hotkey-toast {
        color: $warning;
        text-style: bold;
        height: 1;
    }
    """

    def __init__(
        self,
        script_title: str,
        use_count: int,
        proposed: str,
        *,
        conflict_taken_by: Optional[object] = None,  # Script 占用者
        suffix_suggestion: str = "",  # 冲突时程序提议的 "xy2"
        ai_suggested: bool = False,  # 标题 / 描述区分 "AI 建议" vs "使用频繁"
    ) -> None:
        super().__init__()
        self.script_title = script_title
        self.use_count = use_count
        self.proposed = proposed
        self.conflict_taken_by = conflict_taken_by
        self.suffix_suggestion = suffix_suggestion or proposed
        self.ai_suggested = ai_suggested
        # 输入框初值：冲突态时预填 suffix_suggestion（让用户能直接 OK）
        self._initial_value = self.suffix_suggestion if conflict_taken_by else self.proposed

    def compose(self) -> ComposeResult:
        body_key = "hotkey.ai_suggested_body" if self.ai_suggested else "hotkey.body"
        with Vertical(id="hotkey-modal"):
            yield Static(_t("hotkey.title"), id="hotkey-title")
            yield Static(
                _t(body_key, title=self.script_title, count=self.use_count),
                id="hotkey-desc",
            )
            if self.conflict_taken_by:
                taken_title = getattr(self.conflict_taken_by, "title", "?")
                yield Static(
                    _t(
                        "hotkey.conflict_taken",
                        hk=self.proposed,
                        title=taken_title,
                    ),
                    id="hotkey-suggest",
                )
                if self.suffix_suggestion and self.suffix_suggestion != self.proposed:
                    yield Static(
                        _t("hotkey.suggest_suffix", hk=self.suffix_suggestion),
                        id="hotkey-suggest-suffix",
                    )
                yield Input(
                    value=self._initial_value,
                    id="hotkey-input",
                    placeholder=_t("hotkey.placeholder"),
                )
                yield Static("", id="hotkey-toast")
                with Horizontal(id="hotkey-buttons"):
                    yield Button(_t("hotkey.action_overwrite"), id="hk-ok", variant="success")
                    yield Button(_t("hotkey.action_change"), id="hk-change")
                    yield Button(_t("hotkey.skip"), id="hk-skip")
            else:
                yield Static(
                    _t("hotkey.suggest", suggested=self.proposed), id="hotkey-suggest"
                )
                yield Input(
                    value=self._initial_value,
                    id="hotkey-input",
                    placeholder=_t("hotkey.placeholder"),
                )
                with Horizontal(id="hotkey-buttons"):
                    yield Button(_t("hotkey.ok"), id="hk-ok", variant="success")
                    yield Button(_t("hotkey.skip"), id="hk-skip")
                    yield Button(_t("hotkey.later"), id="hk-later")

    def on_mount(self) -> None:
        self.query_one("#hotkey-input", Input).focus()

    def on_input_changed(self, event: Input.Changed) -> None:
        """输入改变时实时 probe，给冲突提示（不挡用户继续输入）。"""
        if not self.conflict_taken_by:
            return
        from jitap.Memory.script import probe_hotkey  # 懒加载避免循环
        v = event.value.strip()
        taken = probe_hotkey(v) if v else None
        toast = self.query_one("#hotkey-toast", Static)
        if taken and getattr(taken, "script_id", "?") != getattr(
            self.conflict_taken_by, "script_id", "?"
        ):
            toast.update(_t("hotkey.conflict_taken", hk=v, title=taken.title))
        else:
            toast.update("")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self._ok()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id
        if bid == "hk-ok":
            self._ok()
        elif bid == "hk-change":
            # "换一个"：清空输入框，让用户重输
            inp = self.query_one("#hotkey-input", Input)
            inp.value = ""
            inp.focus()
            self.query_one("#hotkey-toast", Static).update("")
        elif bid == "hk-skip":
            self.dismiss("")
        elif bid == "hk-later":
            self.dismiss(None)

    def _ok(self) -> None:
        v = self.query_one("#hotkey-input", Input).value.strip()
        self.dismiss(v if v else "")

    def action_cancel(self) -> None:
        self.dismiss(None)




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
    from jitap.Memory.settings import get_paths
    flag = get_paths().data_dir / ".welcome_shown"
    return not flag.exists()


def mark_welcome_shown() -> None:
    """标记欢迎弹窗已展示。"""
    from jitap.Memory.settings import get_paths
    flag = get_paths().data_dir / ".welcome_shown"
    try:
        flag.parent.mkdir(parents=True, exist_ok=True)
        flag.touch()  # 写个空文件做标记；具体值不重要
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
        from jitap.Memory.script import get_all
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
    """底部状态条：阶段 / agent / 脚本数。"""

    def __init__(self) -> None:
        super().__init__("", id="status-bar")
        self.phase_text = "INPUT"
        self.agent_text = "⏳ agent"
        self.scripts_text = "0 📚"

    def update_scripts_count(self, n: int) -> None:
        """更新脚本数显示。"""
        self.scripts_text = f"{n} 📚"
        self.refresh_text()

    def update_state(
        self,
        phase: str | None = None,
        agent: str | None = None,
    ) -> None:
        if phase is not None:
            self.phase_text = phase
        if agent is not None:
            self.agent_text = agent
        self.refresh_text()

    def refresh_text(self) -> None:
        text = f"[{self.phase_text:>7}] │ {self.agent_text:<14} │ {self.scripts_text}"
        self.update(text)

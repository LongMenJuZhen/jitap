"""
TUI 斜杠命令分发。

把 JitapApp._run_command 的 21 条命令分支搬到这里，主类用一行委托
调用。所有方法接 `app: "JitapApp"` 作为第一个参数。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

from jitap.i18n import t as _t

if TYPE_CHECKING:
    from jitap.TUI.main import JitapApp


async def run_command(app: "JitapApp", cmd: str) -> None:
    """执行斜杠命令。形如 /list /find xxx /clear /help。"""
    app.log(f"[TUI] _run_command: {cmd!r}")
    parts = cmd[1:].split(maxsplit=1)
    name = parts[0].lower() if parts else ""
    arg = parts[1].strip() if len(parts) > 1 else ""

    try:
        from jitap.Memory.script import (
            clear as script_clear,
            get_all,
            get_favorites,
            get_by_hotkey,
        )
        if name in ("help", "?", "h"):
            app._show_command_help()
        elif name in ("list", "ls", "l"):
            app._open_scripts_browser()
        elif name == "recent":
            scripts = get_all()
            recents = sorted(
                [s for s in scripts if s.last_used_at],
                key=lambda s: s.last_used_at, reverse=True,
            )[:10]
            if not recents:
                app.notify(_t("recent.empty"), timeout=2)
            else:
                lines = [_t("recent.title")]
                for s in recents:
                    hk = f" [{s.hotkey}]" if s.hotkey else ""
                    lines.append(f"  {s.title}{hk}  ({s.last_used_at.split('T')[0]})")
                app.notify(chr(10).join(lines), timeout=5)
        elif name in ("fav", "favorites", "f", "bookmarks", "bm"):
            favs = get_favorites()
            if not favs:
                app.notify(_t("fav.empty"), timeout=3)
            else:
                lines = [_t("fav.title")]
                for s in favs:
                    hk = f" [{s.hotkey}]" if s.hotkey else ""
                    lines.append(_t("fav.line_inline", title=s.title, hk=hk, n=s.use_count))
                app.notify(chr(10).join(lines), timeout=5)
        elif name == "stats":
            scripts = get_all()
            total = len(scripts)
            with_hk = sum(1 for s in scripts if s.hotkey)
            favs = sum(1 for s in scripts if s.favorited)
            used = sum(s.use_count for s in scripts)
            app.notify(
                _t("stats.summary", total=total, favs=favs, hk=with_hk, used=used),
                timeout=4,
            )
        elif name in ("clear", "c"):
            app.query = ""
        elif name in ("find", "search"):
            _cmd_find(app, arg)
        elif name == "run":
            _cmd_run(app, arg)
        elif name in ("diag", "diagnose", "check"):
            _cmd_diag(app)
        elif name in ("version", "v"):
            from jitap.jitap_version import get_version
            app.notify(_t("version.line", ver=get_version()), timeout=3)
        elif name in ("about", "info"):
            app.notify(
                chr(10).join([
                    _t("about.title"),
                    _t("about.line1"),
                    _t("about.line2"),
                    _t("about.line3"),
                    _t("about.line4"),
                ]),
                timeout=5,
            )
        elif name == "theme":
            app.dark = not app.dark
            app.notify(_t("theme.toggled", mode=_t("theme.dark") if app.dark else _t("theme.light")), timeout=2)
        elif name == "seed":
            _cmd_seed(app)
        elif name in ("export", "save"):
            _cmd_export(app)
        elif name in ("import", "load"):
            _cmd_import(app, arg)
        elif name == "history":
            app._show_exec_log(tail=30)
        elif name == "log":
            try:
                n = int(arg) if arg else 20
            except ValueError:
                app.notify(_t("log.bad_n", arg=arg), severity="warning", timeout=2)
                return
            app._show_exec_log(tail=n)
        elif name == "rename":
            _cmd_rename(app, arg)
        elif name == "clean":
            _cmd_clean(app)
        elif name in ("dup", "duplicate", "copy"):
            _cmd_dup(app, arg)
        elif name in ("untag", "unmark"):
            _cmd_untag(app, arg)
        elif name == "delete":
            _cmd_delete(app, arg)
        elif name == "top":
            _cmd_top(app)
        elif name == "docs":
            _cmd_docs(app)
        elif name in ("lang", "language"):
            _cmd_lang(app, arg)
        else:
            app.notify(
                _t("common.unknown_cmd", name=name),
                severity="warning", timeout=2,
            )
    except Exception as e:
        app.notify(_t("common.run_fail", err=e), severity="error", timeout=3)


# ======================== 单条命令的实现（短的可放外面，长就近） ========================

def _cmd_find(app: "JitapApp", arg: str) -> None:
    """ /find [-c] <关键词>：-c 表示搜代码。"""
    if not arg:
        app.notify(_t("cmd.no_arg_usage", cmd="/find [-c]"), severity="warning", timeout=2)
        return
    parts = arg.split(maxsplit=1)
    search_code = False
    kw = arg
    if parts[0] == "-c" and len(parts) > 1:
        search_code = True
        kw = parts[1]
    if search_code:
        from jitap.Memory.script import get_all
        found = [s for s in get_all() if kw.lower() in s.code.lower()]
        if not found:
            app.notify(_t("find.no_code_match", kw=kw), timeout=2)
        else:
            lines = [_t("find.code_title", kw=kw, n=len(found))]
            for s in found[:8]:
                hk = f" [{s.hotkey}]" if s.hotkey else ""
                lines.append(f"  {s.title}{hk}")
            app.notify(chr(10).join(lines), timeout=5)
    else:
        if not app._agent_ready:
            app.notify(_t("agent.not_ready"), severity="warning", timeout=2)
            return
        results = app._get_agent().search_history(kw)
        if not results:
            app.notify(_t("find.no_match", kw=kw), timeout=2)
        else:
            lines = [_t("find.title", kw=kw, n=len(results))]
            for r in results[:8]:
                hk = f" [{r.hotkey}]" if r.hotkey else ""
                lines.append(f"  {r.title}{hk}")
            app.notify(chr(10).join(lines), timeout=5)


def _cmd_run(app: "JitapApp", arg: str) -> None:
    """ /run <hotkey>：选中脚本 → REVIEW → 跳过审阅直接执行。"""
    from jitap.Memory.script import get_by_hotkey
    if not arg:
        app.notify(_t("cmd.no_arg_usage", cmd="/run"), severity="warning", timeout=2)
        return
    s = get_by_hotkey(arg)
    if not s:
        app.notify(_t("run.no_hk", hk=arg), severity="warning", timeout=2)
        return
    from jitap.Agent.main import ScriptResult
    from jitap.TUI.main import Phase
    app.selected_script = ScriptResult(
        title=s.title, code=s.code, prompt=s.prompt,
        description=_t("description.use_count", n=s.use_count),
        script_id=s.script_id, hotkey=s.hotkey,
        favorited=s.favorited, use_count=s.use_count,
    )
    app._render_code(app.selected_script)
    app.phase = Phase.REVIEW
    # /run 明确意图：跳过审阅、直接执行
    from jitap.TUI.main import _schedule
    _schedule(app._action_run())


def _cmd_diag(app: "JitapApp") -> None:
    """ /diag：跨多项运行时诊断。"""
    from jitap.Memory.settings import get_config, get_paths
    cfg = get_config()
    paths = get_paths()
    lines = [_t("diag.title")]
    lines.append(_t("diag.data_dir", path=paths.data_dir, mark=_t("diag.mark_ok") if paths.data_dir.exists() else _t("diag.mark_bad")))
    lines.append(_t("diag.config_dir", path=paths.config_dir, mark=_t("diag.mark_ok") if paths.config_dir.exists() else _t("diag.mark_bad")))
    api_key = getattr(cfg.llm, "api_key", "")
    base_url = getattr(cfg.llm, "base_url", "")
    model = getattr(cfg.llm, "model", "")
    lines.append(f"  LLM:       {model} @ {base_url[:30]}{'…' if len(base_url) > 30 else ''}")
    lines.append("  api_key:   " + (_t("diag.api_key_ok") if api_key else _t("diag.api_key_bad")))
    lines.append("  agent:     " + (_t("diag.agent_ready") if app._agent_ready else _t("diag.agent_loading")))
    from jitap.Memory.script import get_stats, is_seeded
    stats = get_stats()
    lines.append(_t("diag.lib_summary", total=stats['total'], favs=stats['favorited'], hk=stats['with_hotkey']))
    lines.append("  seed:    " + (_t("diag.seed_injected") if is_seeded() else _t("diag.seed_not_injected")))
    try:
        from jitap.Memory.vector_store import get_vector_store
        vs = get_vector_store()
        lines.append(f"  embed:   {vs.embed_model_name}")
    except Exception as e:
        lines.append(f"  embed:   ✗ {type(e).__name__}: {str(e)[:40]}")
    app.notify(chr(10).join(lines), timeout=8)


def _cmd_seed(app: "JitapApp") -> None:
    """ /seed：清空再注入预制脚本。"""
    from jitap.Memory.script import seed_if_empty, clear
    from jitap.Memory.seed_scripts import SEED_SCRIPTS
    clear()
    n = seed_if_empty(SEED_SCRIPTS)
    app.notify(_t("seed.reinjected", n=n), timeout=3)


def _cmd_export(app: "JitapApp") -> None:
    """ /export：所有脚本 → JSON。"""
    from jitap.Memory.script import get_all
    from jitap.Memory.settings import get_paths
    scripts = get_all()
    if not scripts:
        app.notify(_t("export.empty"), timeout=2)
        return
    out = get_paths().data_dir / "scripts_export.json"
    data = [
        {
            "title": s.title,
            "code": s.code,
            "prompt": s.prompt,
            "use_count": s.use_count,
            "hotkey": s.hotkey,
            "favorited": s.favorited,
            "last_used_at": s.last_used_at,
        }
        for s in scripts
    ]
    try:
        out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        app.notify(_t("export.done", n=len(scripts), path=out), timeout=4)
    except Exception as e:
        app.notify(_t("export.fail", err=e), severity="error", timeout=3)


def _cmd_import(app: "JitapApp", arg: str) -> None:
    """ /import [path]：从 JSON 恢复脚本。"""
    from jitap.Memory.script import save, set_hotkey, toggle_favorite
    from jitap.Memory.settings import get_paths
    src = arg or str(get_paths().data_dir / "scripts_export.json")
    p = Path(src)
    if not p.exists():
        app.notify(_t("import.no_file", path=src), severity="warning", timeout=3)
        return
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        n = 0
        for item in data:
            s = save(item.get("title") or _t("common.unnamed"), item.get("code", ""), item.get("prompt", ""))
            if item.get("hotkey"):
                set_hotkey(s.script_id, item["hotkey"])
            if item.get("favorited"):
                toggle_favorite(s.script_id)
            n += 1
        app.notify(_t("import.done", path=src, n=n), timeout=4)
    except Exception as e:
        app.notify(_t("import.fail", err=e), severity="error", timeout=3)


def _cmd_rename(app: "JitapApp", arg: str) -> None:
    if not app.selected_script:
        app.notify(_t("rename.no_sel"), severity="warning", timeout=3)
        return
    if not arg:
        app.notify(_t("cmd.no_arg_usage", cmd="/rename"), severity="warning", timeout=2)
        return
    try:
        from jitap.Memory.script import get, _patch_metadata
        s = get(app.selected_script.script_id)
        if s is None:
            app.notify(_t("rename.not_in_history"), severity="warning", timeout=2)
            return
        if _patch_metadata(s.script_id, {"title": arg}):
            app.selected_script.title = arg
            app._render_code(app.selected_script)
            app.notify(_t("rename.done", title=arg), timeout=2)
        else:
            app.notify(_t("rename.fail_simple"), severity="error", timeout=2)
    except Exception as e:
        app.notify(_t("rename.fail", err=e), severity="error", timeout=3)


def _cmd_clean(app: "JitapApp") -> None:
    from jitap.Memory.settings import get_paths
    from jitap.TUI.screens import ConfirmScreen
    log_path = get_paths().data_dir / "exec.log"
    if not log_path.exists():
        app.notify(_t("clean.no_log"), timeout=2)
        return
    size_kb = log_path.stat().st_size / 1024
    def _on_confirm(yes: bool | None) -> None:
        if yes:
            try:
                log_path.unlink()
                app.notify(_t("clean.done", size=size_kb), timeout=2)
            except Exception as e:
                app.notify(_t("clean.fail", err=e), severity="error", timeout=3)
        else:
            app.notify(_t("common.cancel"), timeout=1)
    app.push_screen(ConfirmScreen(_t("clean.confirm_log", kb=size_kb)), _on_confirm)


def _cmd_dup(app: "JitapApp", arg: str) -> None:
    """ /dup <名> 复制一个脚本（标题加「(副本)」）。"""
    from jitap.Memory.script import find_by_title, get_by_hotkey, save
    if not arg:
        app.notify(_t("cmd.no_arg_usage", cmd="/dup"), severity="warning", timeout=2)
        return
    src = get_by_hotkey(arg) or (find_by_title(arg, limit=1) or [None])[0]
    if src is None:
        app.notify(_t("common.not_found", arg=arg), severity="warning", timeout=2)
        return
    new = save(
        title=f"{src.title} {_t('dup.suffix')}",
        code=src.code,
        prompt=src.prompt,
    )
    app.notify(_t("dup.done", title=new.title), timeout=2)


def _cmd_untag(app: "JitapApp", arg: str) -> None:
    """ /untag <名>：清掉脚本的 hotkey。"""
    from jitap.Memory.script import get_by_hotkey, set_hotkey, find_by_title
    if not arg:
        app.notify(_t("cmd.no_arg_usage", cmd="/untag"), severity="warning", timeout=2)
        return
    direct = get_by_hotkey(arg)
    if direct:
        if set_hotkey(direct.script_id, ""):
            app.notify(_t("untag.cleared", title=direct.title), timeout=2)
        else:
            app.notify(_t("untag.fail"), severity="error", timeout=2)
        return
    matches = find_by_title(arg, limit=5)
    if not matches:
        app.notify(_t("common.not_found", arg=arg), severity="warning", timeout=2)
        return
    s_target = matches[0]
    if set_hotkey(s_target.script_id, ""):
        app.notify(_t("untag.cleared", title=s_target.title), timeout=2)
    else:
        app.notify(_t("untag.fail"), severity="error", timeout=2)


def _cmd_delete(app: "JitapApp", arg: str) -> None:
    """ /delete <名|hotkey>：删脚本（需确认）。"""
    from jitap.Memory.script import find_by_title, get_by_hotkey, remove
    from jitap.TUI.screens import ConfirmScreen
    if not arg:
        app.notify(_t("cmd.no_arg_usage", cmd="/delete"), severity="warning", timeout=2)
        return
    direct = get_by_hotkey(arg)
    targets = [direct] if direct else find_by_title(arg, limit=5)
    if not targets:
        app.notify(_t("common.not_found", arg=arg), severity="warning", timeout=2)
        return
    titles = "、".join(s.title for s in targets)
    def _on_confirm(yes: bool | None) -> None:
        if yes:
            try:
                for s2 in targets:
                    remove(s2.script_id)
                app.notify(_t("delete.done", n=len(targets), titles=titles), timeout=3)
            except Exception as e:
                app.notify(_t("delete.fail", err=e), severity="error", timeout=3)
        else:
            app.notify(_t("common.cancel"), timeout=1)
    app.push_screen(
        ConfirmScreen(_t("delete.confirm_bulk", n=len(targets), titles=titles)),
        _on_confirm,
    )


def _cmd_top(app: "JitapApp") -> None:
    """ /top：最常用脚本列表。"""
    from jitap.Memory.script import get_top
    top = get_top(limit=10)
    if not top:
        app.notify(_t("top.empty"), timeout=2)
    else:
        lines = [_t("top.title")]
        for i, s in enumerate(top, 1):
            hk = f" [{s.hotkey}]" if s.hotkey else ""
            star = "⭐" if s.favorited else "  "
            lines.append(_t("top.line_named", i=i, star=star, title=s.title, hk=hk, n=s.use_count))
        app.notify(chr(10).join(lines), timeout=6)


def _cmd_docs(app: "JitapApp") -> None:
    """ /docs：读 README 头部。"""
    readme = Path(__file__).parent.parent / "README.md"
    if not readme.exists():
        app.notify(_t("docs.no_readme"), severity="warning", timeout=2)
        return
    try:
        text = readme.read_text(encoding="utf-8")
        lines = text.splitlines()[:30]
        app.notify(chr(10).join(lines), timeout=8)
    except Exception as e:
        app.notify(_t("docs.read_fail", err=e), severity="error", timeout=3)


def _cmd_lang(app: "JitapApp", arg: str) -> None:
    """ /lang [zh|en|ja]：切换/显示当前语言。"""
    from jitap.i18n import set_lang, get_lang, available_langs
    if not arg:
        app.notify(_t("lang.current", lang=get_lang()), timeout=3)
    elif arg in available_langs():
        set_lang(arg)
        try:
            from jitap.Memory.settings import get_config
            cfg = get_config()
            cfg.set("ui_language", arg) if hasattr(cfg, "set") else None
        except Exception:
            pass
        app.notify(_t("lang.switched", lang=arg), timeout=2)
    else:
        app.notify(_t("lang.unknown", lang=arg, langs=", ".join(available_langs())), severity="warning", timeout=3)

"""测试更多斜杠命令：export / import / history / rename。"""

from __future__ import annotations

import asyncio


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

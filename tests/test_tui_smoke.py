"""TUI smoke test。"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.tui


def test_compose_runs(tmp_data_dir):
    from jitap.TUI.main import JitapApp
    import asyncio

    async def _test():
        app = JitapApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            assert app.query_one("#command-input") is not None
            assert app.query_one("#candidate-list") is not None

    asyncio.run(_test())
    print(f"  [✓] compose")


def test_input_to_review(tmp_data_dir):
    from jitap.TUI.main import JitapApp
    from jitap.Memory.script import save
    import asyncio

    save("PDF 提取", "import pypdf", "把 PDF 转 txt")

    async def _test():
        app = JitapApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            inp = app.query_one("#command-input")
            inp.value = "PDF"
            await pilot.pause()
            from textual.widgets import ListView
            assert len(app.query_one("#candidate-list", ListView).children) > 0

    asyncio.run(_test())
    print(f"  [✓] input flow")


def test_summarize_truncates():
    from jitap.TUI.main import _summarize_output
    long_line = "x" * 500
    summary = _summarize_output(long_line, "", 0)
    assert len(summary) < 200

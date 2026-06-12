"""测试执行日志落盘与 _save_exec_log。"""

from __future__ import annotations


def test_save_exec_log_creates_file(tmp_data_dir):
    """_save_exec_log 应该写到 data_dir/exec.log。"""
    from jitap.TUI.main import JitapApp
    from jitap.Agent.main import ScriptResult
    app = JitapApp()
    script = ScriptResult(title="test", code="x", script_id="x")
    app._save_exec_log(script, "hello", "", 0)

    from jitap.Memory.settings import get_paths
    log_path = get_paths().data_dir / "exec.log"
    assert log_path.exists()
    content = log_path.read_text(encoding="utf-8")
    assert "test" in content
    assert "hello" in content
    assert "returncode: 0" in content


def test_save_exec_log_with_hotkey(tmp_data_dir):
    from jitap.TUI.main import JitapApp
    from jitap.Agent.main import ScriptResult
    app = JitapApp()
    script = ScriptResult(title="foo", code="x", hotkey="fk")
    app._save_exec_log(script, "ok", "warn", 1)
    from jitap.Memory.settings import get_paths
    log_path = get_paths().data_dir / "exec.log"
    content = log_path.read_text(encoding="utf-8")
    assert "fk" in content
    assert "ok" in content
    assert "warn" in content


def test_save_exec_log_none_script(tmp_data_dir):
    from jitap.TUI.main import JitapApp
    app = JitapApp()
    app._save_exec_log(None, "", "", -1)
    from jitap.Memory.settings import get_paths
    log_path = get_paths().data_dir / "exec.log"
    content = log_path.read_text(encoding="utf-8")
    assert "(none)" in content

"""PEP 723 自动注入到 AI 生成的脚本 code 头部。"""
import pytest


def test_inject_empty_requirements_no_op():
    from jitap.Agent.main import _inject_pep723
    code = "import os\nprint(1)\n"
    assert _inject_pep723(code, []) == code


def test_inject_single_dep():
    from jitap.Agent.main import _inject_pep723
    code = "import PyPDF2\nprint(1)\n"
    out = _inject_pep723(code, ["PyPDF2"])
    # 解析回来能拿到 PyPDF2
    from jitap.Memory.pep723 import parse_pep723
    m = parse_pep723(out)
    assert m is not None
    assert m.dependencies == ["PyPDF2"]
    assert m.requires_python == ">=3.12"
    # 原文保留
    assert "import PyPDF2" in out


def test_inject_multi_deps_with_versions():
    from jitap.Agent.main import _inject_pep723
    out = _inject_pep723("import rich\nprint(1)\n", ["PyPDF2", "rich>=13", "requests"])
    from jitap.Memory.pep723 import parse_pep723
    m = parse_pep723(out)
    assert m is not None
    assert m.dependencies == ["PyPDF2", "rich>=13", "requests"]


def test_inject_idempotent():
    """code 已有 PEP 723 块 → 不重复加。"""
    from jitap.Agent.main import _inject_pep723
    code = (
        "# /// script\n"
        "# requires-python = \">=3.12\"\n"
        "# dependencies = [\"pypdf\"]\n"
        "# ///\n"
        "import pypdf\n"
    )
    out = _inject_pep723(code, ["PyPDF2"])  # 用户传了不同的，但 code 已有块
    # 不重复加，原样返回
    assert out == code
    # 解析后是原 pypdf
    from jitap.Memory.pep723 import parse_pep723
    m = parse_pep723(out)
    assert m.dependencies == ["pypdf"]


def test_inject_strips_pip_command():
    """AI 偶尔给 'pip install xxx' 当 requirements——只取最后那个 token。"""
    from jitap.Agent.main import _inject_pep723
    out = _inject_pep723("print(1)\n", ["pip install PyPDF2", "rich"])
    from jitap.Memory.pep723 import parse_pep723
    m = parse_pep723(out)
    assert m.dependencies == ["PyPDF2", "rich"]


def test_inject_normalize_whitespace_and_quotes():
    from jitap.Agent.main import _inject_pep723
    out = _inject_pep723("print(1)\n", [' "PyPDF2"  ', '\'rich\' '])
    from jitap.Memory.pep723 import parse_pep723
    m = parse_pep723(out)
    assert m.dependencies == ["PyPDF2", "rich"]


def test_inject_then_run_via_parse():
    """集成：注入 → 解析 → 走 runtime_venv 真能 import。"""
    from jitap.Agent.main import _inject_pep723
    import asyncio
    import tempfile
    import os
    from jitap.Memory.pep723 import parse_pep723
    from jitap.Memory.runtime_venv import ensure_venv
    from jitap.Memory import settings as settings_mod
    from pathlib import Path

    # 这个测试用真实 data_dir（不污染靠 monkeypatch）
    import os
    data_dir = Path(os.environ.get("TMP")) / "jitap_ai_test" if os.environ.get("TMP") else Path(tempfile.gettempdir()) / "jitap_ai_test"
    config_dir = data_dir / "config"
    data_dir.mkdir(parents=True, exist_ok=True)
    config_dir.mkdir(parents=True, exist_ok=True)

    import pytest
    @pytest.fixture(autouse=False)
    def _noop():
        pass
    # 直接 monkeypatch
    orig = settings_mod.get_paths
    settings_mod.get_paths = lambda: settings_mod.Paths(
        config_dir=config_dir, data_dir=data_dir, lib_dir=data_dir / "lib"
    )
    settings_mod._cfg = None
    try:
        code = "import PyPDF2\nprint('PyPDF2', PyPDF2.__version__)\n"
        injected = _inject_pep723(code, ["PyPDF2"])
        assert "import PyPDF2" in injected
        meta = parse_pep723(injected)
        assert meta is not None
        assert meta.dependencies == ["PyPDF2"]

        async def go():
            info = await ensure_venv(meta.dependencies, meta.requires_python)
            with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8") as f:
                f.write(injected)
                tmp = f.name
            try:
                proc = await asyncio.create_subprocess_exec(
                    str(info.python), tmp,
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                )
                out, err = await proc.communicate()
                assert proc.returncode == 0, f"stderr: {err.decode()}"
                assert b"PyPDF2" in out
            finally:
                os.unlink(tmp)
        asyncio.run(go())
    finally:
        settings_mod.get_paths = orig
        settings_mod._cfg = None

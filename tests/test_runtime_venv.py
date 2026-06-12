"""PEP 723 解析 + 临时 venv 自动装的单元/集成测试。"""
import asyncio
from pathlib import Path

import pytest


def test_parse_pep723_with_deps():
    from jitap.Memory.pep723 import parse_pep723
    src = """
# /// script
# requires-python = ">=3.12"
# dependencies = ["PyPDF2", "rich>=13"]
# ///
import PyPDF2
print(1)
"""
    m = parse_pep723(src)
    assert m is not None
    assert m.requires_python == ">=3.12"
    assert m.dependencies == ["PyPDF2", "rich>=13"]


def test_parse_pep723_jitap_fields():
    from jitap.Memory.pep723 import parse_pep723
    src = """
# /// script
# jitap-title = "PDF 合并"
# jitap-hotkey = "pdf2m"
# jitap-use-count = 5
# ///
import PyPDF2
"""
    m = parse_pep723(src)
    assert m is not None
    assert m.raw["jitap-title"] == "PDF 合并"
    assert m.raw["jitap-hotkey"] == "pdf2m"
    assert m.raw["jitap-use-count"] == 5
    # 没 dependencies 字段 → None
    assert m.dependencies is None


def test_parse_pep723_no_block():
    from jitap.Memory.pep723 import parse_pep723
    assert parse_pep723("print(1)") is None
    assert parse_pep723("") is None


def test_parse_pep723_other_type_ignored():
    """非 script 类型的 /// 块（如 pyright）忽略。"""
    from jitap.Memory.pep723 import parse_pep723
    src = """
# /// pyright
# strict = ["a"]
# ///
print(1)
"""
    assert parse_pep723(src) is None


def test_venv_path_deterministic():
    """同样 deps → 同样路径。"""
    from jitap.Memory.runtime_venv import venv_path_for
    a = venv_path_for(["PyPDF2", "rich"], ">=3.12")
    b = venv_path_for(["rich", "PyPDF2"], ">=3.12")  # 顺序不同
    c = venv_path_for(["PyPDF2", "rich"], ">=3.12")
    assert a.path == b.path == c.path
    # 改 requires-python → 不同
    d = venv_path_for(["PyPDF2", "rich"], ">=3.13")
    assert a.path != d.path
    # 改 deps → 不同
    e = venv_path_for(["PyPDF2", "rich", "extra"], ">=3.12")
    assert a.path != e.path


def test_venv_path_no_collision_between_envs():
    """不同 deps 列表分到不同 venv。"""
    from jitap.Memory.runtime_venv import venv_path_for
    a = venv_path_for(["PyPDF2"], None)
    b = venv_path_for(["requests"], None)
    assert a.path != b.path


@pytest.mark.network
def test_ensure_venv_creates_and_reuses(tmp_path, monkeypatch):
    """集成测试：建 venv + 装 PyPDF2 + 复用。

    标了 network marker 标记——CI 默认跳过；本地跑：
        pytest -m network tests/test_runtime_venv.py
    """
    from jitap.Memory import settings as settings_mod

    data_dir = tmp_path / "jitap_data"
    config_dir = tmp_path / "jitap_config"
    data_dir.mkdir(parents=True, exist_ok=True)
    config_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(
        settings_mod,
        "get_paths",
        lambda: settings_mod.Paths(
            config_dir=config_dir, data_dir=data_dir, lib_dir=data_dir / "lib"
        ),
    )
    settings_mod._cfg = None

    from jitap.Memory.runtime_venv import ensure_venv, venv_path_for

    async def go():
        info1 = await ensure_venv(["PyPDF2"], ">=3.12")
        assert info1.python.exists()
        # 第二次 → 复用
        info2 = await ensure_venv(["PyPDF2"], ">=3.12")
        assert info2.path == info1.path
        assert not info2.needs_install
        # 跑一个 import 测试
        proc = await asyncio.create_subprocess_exec(
            str(info1.python), "-c", "import PyPDF2; print(PyPDF2.__version__)",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        out, _ = await proc.communicate()
        assert proc.returncode == 0, f"PyPDF2 import 失败: {out}"
        assert b"." in out

    asyncio.run(go())

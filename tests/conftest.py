"""
测试公共 fixture。

每个测试都用临时目录跑 VectorStore / LibMemory / ScriptStore，
避免污染用户真实数据。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

# 兜底：源码树直跑（没 `pip install -e .`）时把 src/ 塞进 sys.path。
# CI 必须 `pip install -e .`，这一段只是给"不读 README 的人"保底。
_SRC = Path(__file__).resolve().parent.parent / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

TEST_EMBED_MODEL = os.environ.get("JITAP_TEST_EMBED_MODEL", "nomic-embed-text")


@pytest.fixture(autouse=True)
def _isolate_settings(monkeypatch, tmp_path):
    """全局自动 fixture：每个测试都用临时目录 + 测试专用 embed 模型。

    通过 monkeypatch `Memory.settings.get_paths` 隔离——平台路径是
    platformdirs 管的（XDG_DATA_HOME 等），jitap 不发明 env 覆盖；
    测试只走 patch。
    """
    data_dir = tmp_path / "jitap_data"
    config_dir = tmp_path / "jitap_config"
    data_dir.mkdir(parents=True, exist_ok=True)
    config_dir.mkdir(parents=True, exist_ok=True)

    from jitap.Memory import settings as settings_mod
    monkeypatch.setattr(
        settings_mod,
        "get_paths",
        lambda: settings_mod.Paths(config_dir=config_dir, data_dir=data_dir, lib_dir=data_dir / "lib"),
    )
    monkeypatch.setenv("JITAP_EMBED_MODEL", TEST_EMBED_MODEL)

    # 重置单例 + i18n 回到 zh（避免 /lang en 测试漏出来影响后续中文断言）
    import jitap.Memory.vector_store as vs_mod
    import jitap.i18n
    settings_mod._cfg = None
    vs_mod._vector_store = None
    jitap.i18n.set_lang("zh")

    yield data_dir

    settings_mod._cfg = None
    vs_mod._vector_store = None
    jitap.i18n.set_lang("zh")


@pytest.fixture
def tmp_data_dir(_isolate_settings):
    return _isolate_settings


@pytest.fixture
def fake_chroma(monkeypatch):
    """把 Memory.vector_store.VectorStore 整个短路为内存版。"""
    from tests._chroma_fake import patch_vector_store
    return patch_vector_store(monkeypatch)

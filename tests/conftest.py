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

# 让根目录的 jitap 包可导入
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("PYTHONPATH", str(ROOT))

TEST_EMBED_MODEL = os.environ.get("JITAP_TEST_EMBED_MODEL", "nomic-embed-text")


@pytest.fixture(autouse=True)
def _isolate_settings(monkeypatch, tmp_path):
    """全局自动 fixture：每个测试都用临时目录 + 测试专用 embed 模型。"""
    data_dir = tmp_path / "jitap_data"
    config_dir = tmp_path / "jitap_config"
    data_dir.mkdir(parents=True, exist_ok=True)
    config_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("JITAP_DATA_DIR", str(data_dir))
    monkeypatch.setenv("JITAP_CONFIG_DIR", str(config_dir))
    monkeypatch.setenv("JITAP_EMBED_MODEL", TEST_EMBED_MODEL)

    # 重置单例
    import Memory.settings as settings_mod
    import Memory.vector_store as vs_mod
    settings_mod._cfg = None
    vs_mod._vector_store = None

    yield data_dir

    settings_mod._cfg = None
    vs_mod._vector_store = None


@pytest.fixture
def tmp_data_dir(_isolate_settings):
    return _isolate_settings

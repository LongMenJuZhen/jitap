"""测试配置管理。"""

from __future__ import annotations


def test_data_dir_from_env(tmp_data_dir):
    from Memory.settings import get_paths
    p = get_paths()
    assert p.data_dir == tmp_data_dir
    assert p.lib_dir == tmp_data_dir / "lib"


def test_paths_ensure(tmp_data_dir):
    from Memory.settings import get_paths
    p = get_paths()
    p.ensure()
    assert p.config_dir.exists()
    assert p.lib_dir.exists()


def test_config_reads_toml(tmp_data_dir):
    from Memory.settings import get_config
    cfg = get_config()
    assert isinstance(cfg.embed_model, str)
    assert isinstance(cfg.ui_language, str)
    print(f"  [✓] cfg.embed_model = {cfg.embed_model}")


def test_config_llm_section(tmp_data_dir):
    from Memory.settings import get_config
    cfg = get_config()
    assert hasattr(cfg, "llm")
    assert hasattr(cfg.llm, "api_key")
    assert hasattr(cfg.llm, "base_url")
    assert hasattr(cfg.llm, "model")
    assert cfg.llm.base_url.startswith("http")
    assert len(cfg.llm.api_key) > 0
    print(f"  [✓] cfg.llm = {cfg.llm.model} @ {cfg.llm.base_url[:40]}")

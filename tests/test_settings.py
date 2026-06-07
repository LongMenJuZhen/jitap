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



def test_ollama_url_strips_v1():
    """is_ollama_running 应该兼容 base_url 带 /v1 后缀的情况。"""
    from utils import is_ollama_running
    # 给一个不存在的 URL，应该返回 False 且不抛
    # 这里我们只验证函数能调通，不真去 ping
    import inspect
    src = inspect.getsource(is_ollama_running)
    assert "removesuffix" in src or "/v1" in src
    # 实际调用：用一个不响应的端口（1），快速返回 False
    # 避免 2s 超时等
    import socket
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    free_port = sock.getsockname()[1]
    sock.close()
    result = is_ollama_running(f"http://127.0.0.1:{free_port}/v1")
    assert result is False



def test_jitap_version_reads_pyproject():
    """get_version 应该返回 pyproject 里写的版本。"""
    from jitap_version import get_version
    v = get_version()
    assert isinstance(v, str)
    assert v != "unknown"
    # 形如 "0.1.0" 或 "1.2.3a1"
    import re
    assert re.match(r"^\d+\.\d+\.\d+", v), f"unexpected version: {v!r}"



def test_embed_model_fallback_works(monkeypatch, tmp_path):
    """_resolve_embed_model：配置的 model 不存在时自动 fallback。"""
    from Memory import vector_store
    # 模拟 ollama 返回的模型列表（只有 fallback 中的一个）
    def fake_urlopen(req, timeout=None):
        import json
        from io import BytesIO
        class FakeResp:
            def __init__(self, data):
                self.data = data
            def read(self):
                return self.data.encode("utf-8")
            def __enter__(self): return self
            def __exit__(self, *a): pass
        return FakeResp(json.dumps({"models": [{"name": "nomic-embed-text:latest"}]}))

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    # 想要的 model 不存在
    assert vector_store._resolve_embed_model("nomic-embed-text-v2-moe") == "nomic-embed-text"


def test_embed_model_no_fallback_keeps_requested(monkeypatch, tmp_path):
    """所有 fallback 都不在 → 保留原 model（让 OllamaEmbeddings 自己抛明确错误）。"""
    from Memory import vector_store
    def fake_urlopen(req, timeout=None):
        import json
        from io import BytesIO
        class FakeResp:
            def __init__(self, data):
                self.data = data
            def read(self):
                return self.data.encode("utf-8")
            def __enter__(self): return self
            def __exit__(self, *a): pass
        # 返回空模型列表
        return FakeResp(json.dumps({"models": []}))
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    assert vector_store._resolve_embed_model("custom-model") == "custom-model"


def test_embed_model_exists_returns_same(monkeypatch, tmp_path):
    """model 存在 → 直接返回。"""
    from Memory import vector_store
    def fake_urlopen(req, timeout=None):
        import json
        from io import BytesIO
        class FakeResp:
            def __init__(self, data):
                self.data = data
            def read(self):
                return self.data.encode("utf-8")
            def __enter__(self): return self
            def __exit__(self, *a): pass
        return FakeResp(json.dumps({"models": [
            {"name": "nomic-embed-text-v2-moe:latest"},
            {"name": "nomic-embed-text:latest"},
        ]}))
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    assert vector_store._resolve_embed_model("nomic-embed-text-v2-moe") == "nomic-embed-text-v2-moe"

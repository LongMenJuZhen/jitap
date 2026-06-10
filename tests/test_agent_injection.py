"""测试 Agent 注入逻辑。"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from Agent.main import Agent, ScriptResult


class FakeResponse:
    def __init__(self, text: str = "# fake\nprint('hi')"):
        self.content = [MagicMock(text=text)]


def _make_agent(response_text: str = "# fake\nprint(1)"):
    with patch("Agent.main.Anthropic") as m:
        client = MagicMock()
        client.messages.create.return_value = FakeResponse(response_text)
        m.return_value = client
        return Agent(api_key="sk-test", base_url="https://fake.example/v1", model="test"), client


def test_generate_injects_lib_context(tmp_data_dir):
    agent, client = _make_agent()
    lib_ctx = "--- pypdf ---\nPDF 提取库"
    agent.generate("PDF 转 txt", lib_context=lib_ctx)
    system = client.messages.create.call_args.kwargs["system"]
    assert "pypdf" in system
    assert "PDF 提取库" in system


def test_generate_full_injects_docs(tmp_data_dir):
    from langchain_core.documents import Document
    agent, client = _make_agent()
    docs = [
        Document(page_content="pypdf 提取文字", metadata={"name": "pypdf"}),
        Document(page_content="Pillow 图像处理", metadata={"name": "Pillow"}),
    ]
    agent.generate_full("处理 PDF 和图片", lib_memory_results=docs)
    system = client.messages.create.call_args.kwargs["system"]
    assert "pypdf" in system
    assert "Pillow" in system


def test_search_history(tmp_data_dir, fake_chroma):
    """端到端：save → agent.search_history → ScriptResult 包装。fake_chroma 短路 embed。
    similarity 永远空 → get_related 走 fallback (exact + get_all) 分支，
    仍能验证 ScriptResult 字段装配正确。
    """
    agent, _ = _make_agent()
    from Memory.script import save, clear
    clear()
    save("PDF 提取", "import pypdf", "把 PDF 转 txt")
    save("图片缩放", "from PIL import Image", "缩放")
    save("RSS 解析", "import feedparser", "解析 RSS")
    results = agent.search_history("PDF 转文字", top_k=3)
    assert len(results) > 0
    assert isinstance(results[0], ScriptResult)
    assert "次" in results[0].description


def test_user_instruction_injected(tmp_data_dir):
    from pathlib import Path
    import Memory.settings as settings_mod
    import os
    instr_file = tmp_data_dir / "instr.md"
    instr_file.write_text("USER_CUSTOM_RULE", encoding="utf-8")
    os.environ["JITAP_PROMPT_TO_INJECT"] = str(instr_file)
    settings_mod._cfg = None
    agent, client = _make_agent()
    agent.generate("hello", lib_context="")
    system = client.messages.create.call_args.kwargs["system"]
    assert "USER_CUSTOM_RULE" in system


def test_generate_prompt_includes_hotkey_protocol(tmp_data_dir):
    """_build_system_prompt 应提示 AI 输出 __SUGGESTED_HOTKEY__ 标签。"""
    agent, client = _make_agent()
    client.messages.create.return_value = FakeResponse("print('hi')")
    agent.generate("hello", lib_context="")
    system = client.messages.create.call_args.kwargs["system"]
    assert "__SUGGESTED_HOTKEY__" in system
    # 顺便确认 hotkey 格式提示
    assert "2-8" in system or "2 到 8" in system


# 注：generate_script 流解析 __SUGGESTED_HOTKEY__:xxx 标签的逻辑
# 在 TUI/main.py:_generate_new_script 端（不属于 Agent 层关注范围），
# 测试见 tests/test_tui_features.py（@pytest.mark.tui）。


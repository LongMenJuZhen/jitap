"""
Agent 模块 — 调用 LLM 生成脚本。

通过 Anthropic SDK 的 tool_use 强制结构化输出（title / code /
suggested_hotkey / requirements），避免 TUI 端解析 AI 自由文本。
流式仅用于 thinking；code 一次性 yield（脚本通常 ≤ 30s 生成，
增量解析 partial JSON 的复杂度不值得）。
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import AsyncIterator

from anthropic import Anthropic
from anthropic.types import Message
from jitap.i18n import t as _t

logger = logging.getLogger(__name__)


@dataclass
class ScriptResult:
    """生成的脚本结果。"""
    title: str
    code: str
    prompt: str = ""
    description: str = ""
    is_new: bool = False
    script_id: str = ""
    hotkey: str = ""
    favorited: bool = False
    use_count: int = 0
    suggested_hotkey: str = ""


# 协议标签：Agent 与 TUI 的流式协议。所有"结构性"字段用单独标签
# 一次性 yield，TUI 端按标签分发，不再做正则/围栏清理。
TAG_THINKING = "__THINKING__"
TAG_TITLE = "__TITLE__"
TAG_HOTKEY = "__HOTKEY__"
TAG_CODE = "__CODE__"
TAG_LIB_CONTEXT = "__LIB_CONTEXT__"

# 强制 AI 输出的 tool schema。
SUBMIT_TOOL = {
    "name": "submit_script",
    "description": "Submit a generated Python script along with metadata.",
    "input_schema": {
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "简短的脚本标题，1-50 字符",
            },
            "code": {
                "type": "string",
                "description": "完整的 Python 脚本，不要 markdown 围栏",
            },
            "suggested_hotkey": {
                "type": "string",
                "description": (
                    "推荐的快捷键短语，2-8 字符的小写英文/数字/-，"
                    "不能含空格或中文。空字符串表示无建议。"
                ),
            },
            "requirements": {
                "type": "array",
                "items": {"type": "string"},
                "description": "额外依赖的 pip 包名（无则空数组）",
            },
        },
        "required": ["title", "code"],
    },
}

_HOTKEY_RE = re.compile(r"[^a-z0-9\-]")


def _sanitize_hotkey(raw: str) -> str:
    """normalize AI 给的 hotkey：去非允许字符、限长 8。"""
    if not raw:
        return ""
    return _HOTKEY_RE.sub("", raw.lower())[:8]


def _inject_pep723(code: str, requirements: list[str]) -> str:
    """把 requirements 翻译成 PEP 723 inline metadata 块，插到 code 头部。

    - requirements 空 → 不动 code
    - code 已经含 script 块 → 不重复加（幂等）
    - 插到文件最前（PEP 723 必须在第一行之前，且必须紧贴）
    """
    if not requirements:
        return code
    # 幂等：已有 PEP 723 块就不再加
    if code.lstrip().startswith("# ///"):
        return code
    lines = ["# /// script", "# requires-python = \">=3.12\""]
    deps_toml = ", ".join(f'"{_normalize_req(r)}"' for r in requirements if r.strip())
    if deps_toml:
        lines.append(f"# dependencies = [{deps_toml}]")
    lines.append("# ///")
    return "\n".join(lines) + "\n\n" + code


def _normalize_req(req: str) -> str:
    """清理 AI 给的包名：去空白、引号、`pip install` 命令前缀。"""
    r = req.strip().strip('"\'')
    # `pip install xxx` / `pip i xxx` / `python -m pip install xxx` → 取最后 token
    parts = r.split()
    if len(parts) >= 3 and parts[0] == "pip" and parts[1] in ("install", "i"):
        r = parts[-1]
    elif len(parts) >= 5 and parts[0] == "python" and parts[2] == "pip" and parts[3] in ("install", "i"):
        r = parts[-1]
    return r


class Agent:
    """脚本生成代理，调用任何兼容 Anthropic Messages API 的服务。"""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
    ):
        from jitap.Memory.settings import get_config
        cfg = get_config()
        self.api_key = api_key or cfg.llm.api_key
        self.base_url = base_url or cfg.llm.base_url
        self.model = model or cfg.llm.model

        if not self.api_key:
            raise ValueError("LLM api_key 未配置，请在 config.toml 的 [llm] 节设置 api_key")

        self.client = Anthropic(
            api_key=self.api_key,
            base_url=self.base_url,
        )

    # ======================== prompt 构建 ========================

    def _build_system_prompt(self, lib_context: str) -> str:
        return (
            "你是一个专业的 Python 脚本生成助手。\n"
            "用户会用中文描述他们想要完成的任务，你必须通过调用 "
            "`submit_script` 工具提交结果（不要在文本里直接输出代码）。\n\n"
            "## 可用的库文档（仅供参考）：\n"
            f"{lib_context}\n\n"
            "## 字段约定：\n"
            "- title：脚本简短标题，1-50 字符。\n"
            "- code：完整可运行 Python，含 main / __name__ 守卫。**不要**包 markdown ``` 围栏。\n"
            "- suggested_hotkey：推荐快捷键，2-8 字符的小写英文/数字/-，不能用空格或中文；"
            "无建议就传空串。\n"
            "- requirements：额外 pip 包，无则 []。\n"
        )

    def _build_user_prompt(self, prompt: str) -> str:
        return f"用户请求：{prompt}\n\n请调用 submit_script 工具提交脚本。"

    def _inject_user_instruction(self, lib_context: str) -> str:
        from jitap.Memory.settings import get_config
        from pathlib import Path
        path = get_config().prompt_to_inject
        if not path:
            return lib_context
        try:
            p = Path(path)
            if not p.exists():
                return lib_context
            user_instr = p.read_text(encoding="utf-8")
            return f"{user_instr}\n\n{lib_context}"
        except Exception:
            return lib_context

    @staticmethod
    def _build_lib_context(docs) -> str:
        if not docs:
            return "（无可用库文档）"
        return "\n\n".join(
            f"--- {doc.metadata.get('name', 'unknown')} ---\n{doc.page_content[:1000]}"
            for doc in docs
        )

    # ======================== 同步 / 流式 ========================

    def _extract_tool_input(self, message: Message) -> dict:
        """从 response.content 找 type=tool_use 且 name=submit_script 的块。"""
        for block in message.content:
            # Pydantic 风格：block.type == "tool_use"
            if getattr(block, "type", None) == "tool_use" and getattr(block, "name", None) == SUBMIT_TOOL["name"]:
                raw = getattr(block, "input", {}) or {}
                # input 可能是 dict 也可能是 JSON 字符串（取决于 SDK 版本）
                if isinstance(raw, str):
                    try:
                        return json.loads(raw)
                    except json.JSONDecodeError:
                        logger.warning("[Agent] tool_use input 非合法 JSON: %r", raw[:200])
                        return {}
                return dict(raw)
        logger.warning("[Agent] 未找到 submit_script 工具调用，content=%r", message.content)
        return {}

    def _input_to_script(
        self,
        tool_input: dict,
        prompt: str,
        title_fallback: str,
    ) -> ScriptResult:
        """tool_use input → ScriptResult。处理 title / hotkey 缺失。

        如果 AI 报告了 `requirements`，自动转成 PEP 723 inline metadata
        块塞到 code 头部——下次 run 时 jitap 会自动建 venv 装包。
        """
        title = (tool_input.get("title") or "").strip() or title_fallback
        code = tool_input.get("code") or ""
        hotkey = _sanitize_hotkey(tool_input.get("suggested_hotkey") or "")
        requirements = tool_input.get("requirements") or []
        code = _inject_pep723(code, requirements)
        return ScriptResult(
            title=title,
            code=code,
            prompt=prompt,
            suggested_hotkey=hotkey,
        )

    def generate(self, prompt: str, lib_context: str = "", max_tokens: int = 4096) -> ScriptResult:
        """同步生成脚本。"""
        lib_context = self._inject_user_instruction(lib_context)
        system = self._build_system_prompt(lib_context)
        user = self._build_user_prompt(prompt)

        logger.debug(
            "[Agent.generate] start model=%s base_url=%s max_tokens=%d lib_ctx_len=%d",
            self.model, self.base_url, max_tokens, len(lib_context),
        )
        response = self.client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            tools=[SUBMIT_TOOL],
            tool_choice={"type": "tool", "name": SUBMIT_TOOL["name"]},
            messages=[{"role": "user", "content": [{"type": "text", "text": user}]}],
        )

        tool_input = self._extract_tool_input(response)
        title_fallback = prompt[:20] + ("..." if len(prompt) > 20 else "")
        result = self._input_to_script(tool_input, prompt, title_fallback)
        logger.debug(
            "[Agent.generate] ok code_len=%d title=%r hotkey=%r",
            len(result.code), result.title, result.suggested_hotkey,
        )
        return result

    def generate_stream(
        self,
        prompt: str,
        lib_context: str = "",
        max_tokens: int = 4096,
    ) -> AsyncIterator[str]:
        """流式生成脚本：thinking 实时 yield；code / title / hotkey 一次性 yield。

        协议（与 TUI 共享）：
          __THINKING__<chunk>   — 流式 thinking 块
          __TITLE__<text>       — 一次性，AI 给的标题
          __HOTKEY__<text>      — 一次性，AI 给的快捷键建议
          __CODE__<text>        — 一次性，完整 code
        """
        system = self._build_system_prompt(lib_context)
        user = self._build_user_prompt(prompt)

        logger.debug(
            "[Agent.generate_stream] start model=%s",
            self.model,
        )
        with self.client.messages.stream(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            tools=[SUBMIT_TOOL],
            tool_choice={"type": "tool", "name": SUBMIT_TOOL["name"]},
            messages=[{"role": "user", "content": [{"type": "text", "text": user}]}],
        ) as stream:
            for event in stream:
                etype = getattr(event, "type", None)
                if etype == "content_block_start":
                    block = getattr(event, "content_block", None)
                    btype = getattr(block, "type", None)
                    if btype == "thinking":
                        yield f"{TAG_THINKING_START}\n"
                elif etype == "content_block_delta":
                    delta = getattr(event, "delta", None)
                    if getattr(delta, "type", None) == "thinking_delta":
                        yield f"{TAG_THINKING}{getattr(delta, 'thinking', '')}"
                    # tool_use 的 input_json_delta 不处理——等 final_message 一次性拿
            # 流结束后：拿 final message 提取 tool input
            final = stream.get_final_message()
            tool_input = self._extract_tool_input(final)
            title_fallback = prompt[:20] + ("..." if len(prompt) > 20 else "")
            result = self._input_to_script(tool_input, prompt, title_fallback)
            yield f"{TAG_TITLE}{result.title}\n"
            if result.suggested_hotkey:
                yield f"{TAG_HOTKEY}{result.suggested_hotkey}\n"
            yield f"{TAG_CODE}{result.code}\n"
            logger.debug("[Agent.generate_stream] done code_len=%d", len(result.code))

    def generate_full(
        self,
        prompt: str,
        lib_memory_results: list,
        max_tokens: int = 4096,
    ) -> ScriptResult:
        return self.generate(
            prompt,
            lib_context=self._build_lib_context(lib_memory_results),
            max_tokens=max_tokens,
        )

    # ======================== 高级接口（供 TUI 调用） ========================

    def search_history(self, query: str, top_k: int = 5) -> list[ScriptResult]:
        from jitap.Memory import script
        scripts = script.get_related(query)[:top_k]
        return [
            ScriptResult(
                title=s.title,
                code=s.code,
                prompt=s.prompt,
                description=_t("agent.search_result_desc", n=s.use_count, prompt=s.prompt[:30]),
                script_id=s.script_id,
                hotkey=s.hotkey,
                favorited=s.favorited,
                use_count=s.use_count,
            )
            for s in scripts
        ]

    async def generate_script(
        self,
        query: str,
        top_k: int = 3,
        use_thinking: bool = True,
    ):
        """TUI 调用的主入口。yield 协议标签块。

        注意：think 模式与 tool_use 强约束目前不完全兼容（Anthropic API
        不允许 thinking + tool_choice=tool 一起）。这里 use_thinking 仅
        留作接口占位，落到 SDK 时**忽略**——tool_use 已能保证结构化。
        """
        from jitap.Memory.lib import LibMemory
        lib = LibMemory()
        lib_results = lib.get_lib_memory(query, top_k=top_k)
        names = [d.metadata.get("name", "?") for d in lib_results]
        yield f"{TAG_LIB_CONTEXT}:{','.join(names)}\n"

        lib_context = self._build_lib_context(lib_results)
        system = self._build_system_prompt(lib_context)
        user = self._build_user_prompt(query)

        kwargs = dict(
            model=self.model,
            max_tokens=4096,
            system=system,
            tools=[SUBMIT_TOOL],
            tool_choice={"type": "tool", "name": SUBMIT_TOOL["name"]},
            messages=[{"role": "user", "content": [{"type": "text", "text": user}]}],
        )
        if use_thinking:
            kwargs["max_tokens"] = 4096 + 2048

        logger.debug(
            "[Agent.generate_script] start model=%s use_thinking=%s top_k=%d",
            self.model, use_thinking, top_k,
        )
        with self.client.messages.stream(**kwargs) as stream:
            for event in stream:
                etype = getattr(event, "type", None)
                if etype == "content_block_start":
                    block = getattr(event, "content_block", None)
                    if getattr(block, "type", None) == "thinking":
                        yield f"{TAG_THINKING_START}\n"
                elif etype == "content_block_delta":
                    delta = getattr(event, "delta", None)
                    if getattr(delta, "type", None) == "thinking_delta":
                        yield f"{TAG_THINKING}{getattr(delta, 'thinking', '')}"
            final = stream.get_final_message()
            tool_input = self._extract_tool_input(final)
            title_fallback = query[:20] + ("..." if len(query) > 20 else "")
            result = self._input_to_script(tool_input, query, title_fallback)
            yield f"{TAG_TITLE}{result.title}\n"
            if result.suggested_hotkey:
                yield f"{TAG_HOTKEY}{result.suggested_hotkey}\n"
            yield f"{TAG_CODE}{result.code}\n"


# 单独导出 THINKING_START（流式协议扩展位，老代码用 __THINKING_START__ 字面量）
TAG_THINKING_START = "__THINKING_START__"

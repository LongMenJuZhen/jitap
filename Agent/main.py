"""
Agent 模块 — 调用 LLM 生成脚本。

从 LibMemory 获取相关包的 README 作为上下文，
构建提示词，让 AI 生成 Python 脚本。
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import AsyncIterator
from anthropic import Anthropic
from i18n import t as _t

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
    suggested_hotkey: str = ""  # AI 在生成脚本时建议的快捷键；空 = 无建议


class Agent:
    """脚本生成代理，调用任何兼容 Anthropic Messages API 的服务。"""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
    ):
        from Memory.settings import get_config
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

    def _build_system_prompt(self, lib_context: str) -> str:
        """构建系统提示词。"""
        return (
            f"你是一个专业的 Python 脚本生成助手。\n"
            f"用户会用中文描述他们想要完成的任务，你生成对应的 Python 脚本。\n\n"
            f"## 可用的库文档（仅供参考）：\n"
            f"{lib_context}\n\n"
            f"## 要求：\n"
            f"- 只输出一个完整的、可运行的 Python 脚本，不要有任何额外解释\n"
            f"- 如果需要额外依赖，请在脚本开头用 `# requirements: xxx` 注释说明\n"
            f"- 脚本应该是独立可执行的，带 main 函数或 if __name__ == '__main__' 块\n"
            f"- 脚本生成完后，**另起一行**输出 `__SUGGESTED_HOTKEY__:<2-8 字符的小写英文短语>` 作为推荐快捷键（例如 `__SUGGESTED_HOTKEY__:img-resize`）。短语用 `-` 或字母数字，不用空格或中文\n"
        )

    def _build_user_prompt(self, prompt: str) -> str:
        """构建用户提示词。"""
        return f"用户请求：{prompt}\n\n请生成对应的 Python 脚本："

    def _inject_user_instruction(self, lib_context: str) -> str:
        from Memory.settings import get_config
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
            messages=[
                {"role": "user", "content": [{"type": "text", "text": user}]}
            ],
        )

        code = response.content[0].text
        title = self._extract_title(code, prompt)
        logger.debug("[Agent.generate] ok code_len=%d title=%r", len(code), title)
        return ScriptResult(
            title=title,
            code=code,
            prompt=prompt,
        )

    def generate_stream(self, prompt: str, lib_context: str = "", max_tokens: int = 4096) -> AsyncIterator[str]:
        """流式生成脚本，yield 代码片段。"""
        system = self._build_system_prompt(lib_context)
        user = self._build_user_prompt(prompt)

        logger.debug(
            "[Agent.generate_stream] start model=%s base_url=%s",
            self.model, self.base_url,
        )
        with self.client.messages.stream(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            messages=[
                {"role": "user", "content": [{"type": "text", "text": user}]}
            ],
        ) as stream:
            for text in stream.text_stream:
                yield text
            logger.debug("[Agent.generate_stream] done")

    def _extract_title(self, code: str, prompt: str) -> str:
        """从代码中提取标题。"""
        lines = code.strip().splitlines()
        for line in lines[:5]:
            line = line.strip()
            if line.startswith("#"):
                title = line.lstrip("#").strip()
                if title and len(title) < 50:
                    return title
        return prompt[:20] + ("..." if len(prompt) > 20 else "")

    @staticmethod
    def _build_lib_context(docs) -> str:
        """把 lib 检索结果拼成 RAG 上下文文本。"""
        if not docs:
            return "（无可用库文档）"
        return "\n\n".join(
            f"--- {doc.metadata.get('name', 'unknown')} ---\n{doc.page_content[:1000]}"
            for doc in docs
        )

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
        from Memory import script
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
        from Memory.lib import LibMemory
        lib = LibMemory()
        lib_results = lib.get_lib_memory(query, top_k=top_k)
        names = [d.metadata.get("name", "?") for d in lib_results]
        yield f"__LIB_CONTEXT__:{','.join(names)}\n"

        lib_context = self._build_lib_context(lib_results)
        system = self._build_system_prompt(lib_context)
        user = self._build_user_prompt(query)

        kwargs = dict(
            model=self.model,
            max_tokens=4096,
            system=system,
            messages=[{"role": "user", "content": [{"type": "text", "text": user}]}],
        )
        if use_thinking:
            kwargs["thinking"] = {"type": "enabled", "budget_tokens": 2048}
            kwargs["max_tokens"] = 4096 + 2048

        logger.debug(
            "[Agent.generate_script] start model=%s use_thinking=%s top_k=%d",
            self.model, use_thinking, top_k,
        )
        with self.client.messages.stream(**kwargs) as stream:
            for event in stream:
                if hasattr(event, "type"):
                    if event.type == "content_block_start":
                        block = event.content_block
                        if hasattr(block, "type"):
                            if block.type == "thinking":
                                yield "__THINKING_START__\n"
                            elif block.type == "text":
                                yield "__TEXT_START__\n"
                    elif event.type == "content_block_delta":
                        delta = event.delta
                        if hasattr(delta, "thinking"):
                            yield f"__THINKING__{delta.thinking}"
                        elif hasattr(delta, "text"):
                            yield delta.text

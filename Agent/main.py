"""
Agent 模块 — 调用 LLM 生成脚本。

从 LibMemory 获取相关包的 README 作为上下文，
构建提示词，让 AI 生成 Python 脚本。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import AsyncIterator

from anthropic import Anthropic


@dataclass
class ScriptResult:
    """生成的脚本结果。"""
    title: str
    code: str
    prompt: str = ""


class Agent:
    """脚本生成代理，调用 MiniMax API。"""

    # 默认模型
    DEFAULT_MODEL = "MiniMax-M3"

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
    ):
        from Memory.settings import get_settings
        settings = get_settings()

        self.api_key = api_key or settings.minimax_api_key
        self.base_url = base_url or settings.minimax_base_url
        self.model = model or self.DEFAULT_MODEL

        if not self.api_key:
            raise ValueError("MiniMax API key 未配置，请在 config.toml 中设置 minimax.api_key")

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
        )

    def _build_user_prompt(self, prompt: str) -> str:
        """构建用户提示词。"""
        return f"用户请求：{prompt}\n\n请生成对应的 Python 脚本："

    def generate(self, prompt: str, lib_context: str = "", max_tokens: int = 4096) -> ScriptResult:
        """同步生成脚本。"""
        system = self._build_system_prompt(lib_context)
        user = self._build_user_prompt(prompt)

        response = self.client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            messages=[
                {"role": "user", "content": [{"type": "text", "text": user}]}
            ],
        )

        code = response.content[0].text
        # 简单提取标题：取代码第一行的注释或函数名
        title = self._extract_title(code, prompt)

        return ScriptResult(
            title=title,
            code=code,
            prompt=prompt,
        )

    def generate_stream(self, prompt: str, lib_context: str = "", max_tokens: int = 4096) -> AsyncIterator[str]:
        """流式生成脚本，yield 代码片段。"""
        import asyncio
        system = self._build_system_prompt(lib_context)
        user = self._build_user_prompt(prompt)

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

    def _extract_title(self, code: str, prompt: str) -> str:
        """从代码中提取标题。"""
        lines = code.strip().splitlines()
        # 优先取第一行注释
        for line in lines[:5]:
            line = line.strip()
            if line.startswith("#"):
                title = line.lstrip("#").strip()
                if title and len(title) < 50:
                    return title
        # fallback：取前20字 prompt
        return prompt[:20] + ("..." if len(prompt) > 20 else "")

    def generate_full(
        self,
        prompt: str,
        lib_memory_results: list,
        max_tokens: int = 4096,
    ) -> ScriptResult:
        """带包上下文地生成脚本。

        Args:
            prompt: 用户指令
            lib_memory_results: LibMemory.search() 返回的文档列表
            max_tokens: 最大 token 数
        """
        # 构建库上下文
        if lib_memory_results:
            docs_text = "\n\n".join(
                f"--- {doc.metadata.get('name', 'unknown')} ---\n{doc.page_content[:1000]}"
                for doc in lib_memory_results
            )
        else:
            docs_text = "（无可用库文档）"

        return self.generate(prompt, lib_context=docs_text, max_tokens=max_tokens)

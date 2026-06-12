"""PEP 723 inline script metadata 解析。

PEP 723 格式：脚本头部的 `# /// script ... # ///` 块，TOML 语法。
关键字段：`requires-python`、`dependencies`（list[str]）。

例：
    # /// script
    # requires-python = ">=3.12"
    # dependencies = ["PyPDF2"]
    # ///
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from typing import Optional


_SCRIPT_BLOCK = re.compile(
    r"^# /// (?P<type>[a-zA-Z0-9-]+)\r?\n"
    r"(?P<body>(?:^#(?:[^/\n]|/(?!/)|/[^/\n])*\r?\n)+)"
    r"^# ///\r?\n?",
    re.MULTILINE,
)


@dataclass(frozen=True)
class ScriptMeta:
    """解析出的 PEP 723 metadata。

    None = 字段缺失；空 list = 字段存在但空（语义不同）。
    """
    requires_python: Optional[str]
    dependencies: Optional[list[str]]
    raw: dict  # 完整 TOML 字典，dream 读 jitap-* 字段用


def parse_pep723(source: str) -> Optional[ScriptMeta]:
    """从脚本源码解析 PEP 723 metadata 块。返回 None = 没有 script 块。

    只解析 `# /// script` 块（PEP 723 类型），其他类型（pyright 等）忽略。
    """
    m = _SCRIPT_BLOCK.search(source)
    if not m or m.group("type") != "script":
        return None
    # 把每行 # 前缀去掉，拼成合法 TOML
    body_lines = []
    for line in m.group("body").splitlines():
        if not line.startswith("#"):
            return None  # 块格式损坏
        body_lines.append(line[1:].lstrip())  # 去掉 `#` 和一个空格（如果有）
    toml_text = "\n".join(body_lines)
    try:
        data = tomllib.loads(toml_text)
    except tomllib.TOMLDecodeError:
        return None
    deps = data.get("dependencies")
    if deps is not None and not isinstance(deps, list):
        deps = None
    return ScriptMeta(
        requires_python=data.get("requires-python"),
        dependencies=deps,
        raw=data,
    )

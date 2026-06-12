"""Memory 模块 — jitap 的记忆层。

子模块：
- settings  — 配置（Dynaconf + 派生路径）
- lib       — PyPI 包 README 的向量记忆库
- script    — 脚本历史管理（Chroma 是唯一真相）

用法：
    from jitap.Memory.settings import get_config, get_paths
    import Memory.script as script  # 用 save / get / get_related / ...
    from jitap.Memory.lib import LibMemory  # 仅在需要 RAG 时才 import
    from jitap.Memory.safety import check_dangerous  # 危险脚本检测
"""

# 注意：此处只导入 settings（轻量），script/lib 都不 eager import，
# 否则会拉起 langchain_chroma / langchain_ollama / torch，阻塞 TUI 启动。
from jitap.Memory.settings import get_config, get_paths

__all__ = ["get_config", "get_paths"]

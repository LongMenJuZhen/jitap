"""
Memory 模块 — jitap 的记忆层。

子模块：
- settings  — 配置（Dynaconf + 派生路径）
- lib       — PyPI 包 README 的向量记忆库
- script    — 脚本历史管理（Chroma 是唯一真相）

用法：
    from Memory.settings import get_config, get_paths
    from Memory.lib import LibMemory
    from Memory.script import Script
    import Memory.script as script  # 用 save / get / get_related / ...
"""

from Memory.settings import get_config, get_paths
from Memory.lib import LibMemory
from Memory.script import Script

__all__ = ["get_config", "get_paths", "LibMemory", "Script"]

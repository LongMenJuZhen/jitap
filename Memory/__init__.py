"""
Memory 模块 — jitap 的记忆层。

子模块：
- settings  — 全局配置管理
- lib       — PyPI 包 README 的向量记忆库
- script    — 脚本历史的持久化管理

用法：
    from Memory.settings import get_settings
    from Memory.lib import LibMemory
    from Memory.script import Script, ScriptHistory
"""

from Memory.settings import get_settings
from Memory.lib import LibMemory, ScriptVDB
from Memory.script import Script, ScriptHistory

__all__ = ["get_settings", "LibMemory", "ScriptVDB", "Script", "ScriptHistory"]

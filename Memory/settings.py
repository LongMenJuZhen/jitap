"""
配置模块。

平台路径由 platformdirs 决定。配置加载用 Dynaconf 原生 "first existing wins"：
- 用户目录有 config.toml → 用它
- 没有 → 直接用包里默认（Memory/Config/config.toml）
不再有"自动复制"或"追加 [default.llm] 节"之类的逻辑——Dynaconf 列表加载就够。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from dynaconf import Dynaconf
from platformdirs import user_config_dir, user_data_dir


APP_NAME = "jitap"
PACKAGE_CONFIG = Path(__file__).parent / "Config" / "config.toml"


# ======================== 派生路径 ========================

@dataclass(frozen=True)
class Paths:
    """从 platformdirs 派生的路径。"""
    config_dir: Path
    data_dir: Path
    lib_dir: Path

    def ensure(self) -> None:
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.lib_dir.mkdir(parents=True, exist_ok=True)


def get_paths() -> Paths:
    config_dir = Path(user_config_dir(APP_NAME))
    data_dir = Path(user_data_dir(APP_NAME))
    return Paths(
        config_dir=config_dir,
        data_dir=data_dir,
        lib_dir=data_dir / "lib",
    )


# ======================== Dynaconf 单例 ========================

def _config_files() -> list[str]:
    """Dynaconf 加载列表：[用户文件, 包默认]。
    Dynaconf 的行为就是"第一个存在的文件优先，后面的作为 fallback"——
    等价于"用户有就用用户的，否则用包里的"，但不用自己写 if/else。
    """
    return [
        str(get_paths().config_dir / "config.toml"),
        str(PACKAGE_CONFIG),
    ]


_cfg: Dynaconf | None = None


def get_config() -> Dynaconf:
    """获取 Dynaconf 单例。直接 `cfg.embed_model`、`cfg.llm.api_key` 访问。"""
    global _cfg
    if _cfg is None:
        _cfg = Dynaconf(
            environments=True,
            default_environment="default",
            settings_files=_config_files(),
            env_prefix="JITAP",
            envvar_prefix="JITAP",
            lowercase_read=True,
            merge_enabled=True,
        )
    return _cfg


# 向后兼容：旧代码 `get_settings()` 仍可用
def get_settings():
    """已废弃。请改用 `get_config()` 拿 Dynaconf + `get_paths()` 拿路径。"""
    return get_config()

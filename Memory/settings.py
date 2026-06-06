"""
配置模块。

- 静态配置（toml + env var）通过 Dynaconf 直接访问
- 派生路径（基于 platformdirs）放在 Paths 里
"""

from __future__ import annotations

import shutil
import tomllib
from dataclasses import dataclass
from pathlib import Path

from dynaconf import Dynaconf
from platformdirs import user_config_dir, user_data_dir


APP_NAME = "jitap"
PACKAGE_CONFIG = Path(__file__).parent / "Config" / "config.toml"


def _config_dir() -> Path:
    """配置目录。env var JITAP_CONFIG_DIR > platformdirs。"""
    import os
    env = os.environ.get("JITAP_CONFIG_DIR")
    if env:
        return Path(env)
    return Path(user_config_dir(APP_NAME))


def _config_path() -> Path:
    return _config_dir() / "config.toml"


def _ensure_config_exists() -> None:
    """首次启动时把包内默认 config.toml 复制到 user_config_dir。

    如果已有配置文件但缺少 [default] 节（旧格式），自动备份后替换。
    """
    target = _config_path()
    if not PACKAGE_CONFIG.exists():
        return
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PACKAGE_CONFIG, target)
        return
    # 检测：配置存在但缺 [default.llm]
    try:
        data = tomllib.loads(target.read_text(encoding="utf-8"))
        if "default" in data and "llm" in data.get("default", {}):
            return  # 已有 [default.llm]，无需迁移
        # 有 [default] 但缺 [default.llm]：从包配置追加 llm 节
        if "default" in data:
            pkg_data = tomllib.loads(PACKAGE_CONFIG.read_text(encoding="utf-8"))
            llm_section = pkg_data.get("default", {}).get("llm")
            if llm_section:
                lines = ["", "[default.llm]"]
                for k, v in llm_section.items():
                    lines.append(f'{k} = "{v}"')
                with open(target, "a", encoding="utf-8") as f:
                    f.write("\n".join(lines) + "\n")
                return
    except Exception:
        pass  # 解析失败，强制替换
    backup = target.with_suffix(".toml.bak")
    shutil.copy2(target, backup)
    shutil.copy2(PACKAGE_CONFIG, target)


# ======================== 派生路径 ========================

@dataclass(frozen=True)
class Paths:
    """从 platformdirs / env var 派生的路径。"""
    config_dir: Path
    data_dir: Path
    lib_dir: Path

    def ensure(self) -> None:
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.lib_dir.mkdir(parents=True, exist_ok=True)


def _data_dir() -> Path:
    """数据目录。env var JITAP_DATA_DIR > platformdirs。"""
    import os
    env = os.environ.get("JITAP_DATA_DIR")
    if env:
        return Path(env)
    return Path(user_data_dir(APP_NAME))


def get_paths() -> Paths:
    return Paths(
        config_dir=_config_dir(),
        data_dir=_data_dir(),
        lib_dir=_data_dir() / "lib",
    )


# ======================== Dynaconf 单例 ========================

_cfg: Dynaconf | None = None


def get_config() -> Dynaconf:
    """获取 Dynaconf 单例。直接 `cfg.embed_model`、`cfg.llm.api_key` 访问。"""
    global _cfg
    if _cfg is None:
        _ensure_config_exists()
        _cfg = Dynaconf(
            environments=True,
            default_environment="default",
            settings_files=[str(_config_path())],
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

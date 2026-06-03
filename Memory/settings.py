"""
Settings 模块 — 全局配置管理。

路径由 platformdirs 管理（跨平台标准位置）：
- 配置：user_config_dir（~/.config/jitap/）
- 数据：user_data_dir（~/.local/share/jitap/）

优先级（高 → 低）：
1. 命令行 flag 覆盖（overrides 参数）
2. 环境变量（如 JITAP_DATA_DIR）
3. platformdirs 默认位置
"""

from __future__ import annotations

from pathlib import Path

from dynaconf import Dynaconf
from platformdirs import user_config_dir, user_data_dir


class Settings:
    """Memory 模块的全局配置管理器。"""

    APP_NAME = "jitap"

    def __init__(self, overrides: dict | None = None):
        self._overrides = overrides or {}
        self._cfg = Dynaconf(
            settings_files=[self.config_path],
            merge_enabled=True,
            env_prefix="JITAP",
            lowercase_read=True,
        )
        self._cfg.update(self._normalize_keys(self._overrides))
        self._ensure_config_exists()

    def _normalize_keys(self, d: dict) -> dict:
        """统一 key 格式：prefer_package → default.prefer_package。"""
        result = {}
        for key, value in d.items():
            if "." in key:
                result[key] = value
            else:
                result[f"default.{key}"] = value
        return result

    @property
    def config_path(self) -> Path:
        """配置文件路径（config.toml）。"""
        return self.config_dir / "config.toml"

    def _ensure_config_exists(self) -> None:
        """如果 config.toml 不存在或缺少 minimax 配置，从包内默认配置补充。"""
        default_config = Path(__file__).parent / "Config" / "config.toml"
        if not default_config.exists():
            return

        if not self.config_path.exists():
            # 完全不存在，直接复制
            self.config_dir.mkdir(parents=True, exist_ok=True)
            import shutil
            shutil.copy2(default_config, self.config_path)
        else:
            # 存在但可能缺少 minimax 配置，检查并补充
            import tomllib
            try:
                with open(self.config_path, "rb") as f:
                    current = tomllib.load(f)
                if "minimax" not in current.get("default", {}):
                    # 缺少 minimax，追加到文件
                    with open(self.config_path, "a", encoding="utf-8") as f:
                        f.write("\n[default.minimax]\n")
                        f.write("# MiniMax API 配置\n")
                        f.write('api_key = ""\n')
                        f.write('base_url = "https://api.minimax.com/anthropic/v1"\n')
            except Exception:
                pass

    @property
    def config_dir(self) -> Path:
        """配置目录，fallback 到 platformdirs。"""
        return Path(user_config_dir(self.APP_NAME))

    @property
    def data_dir(self) -> Path:
        """数据目录，fallback 到 platformdirs。"""
        path = self._cfg("default.data_dir", default=None)
        if path:
            return Path(path)
        # user_data_dir 默认会加 APP_NAME，所以直接用
        return Path(user_data_dir(self.APP_NAME))

    @property
    def scripts_dir(self) -> Path:
        """脚本存储目录（data_dir/Scripts）。"""
        return self.data_dir / "Scripts"

    @property
    def lib_dir(self) -> Path:
        """PyPI 包索引存储目录（data_dir/lib）。"""
        return self.data_dir / "lib"

    def ensure_dirs(self) -> None:
        """确保所有持久化目录存在。"""
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.scripts_dir.mkdir(parents=True, exist_ok=True)
        self.lib_dir.mkdir(parents=True, exist_ok=True)

    # ======================== 核心配置项 ========================

    @property
    def prefer_packages(self) -> set[str]:
        """偏好库列表，供 LibMemory 索引。"""
        pkgs = self._cfg("default.prefer_package", default=[])
        return set(pkgs) if isinstance(pkgs, list) else set()

    @prefer_packages.setter
    def prefer_packages(self, pkgs: list[str]) -> None:
        self._cfg["default.prefer_package"] = pkgs

    @property
    def embed_model(self) -> str:
        """Ollama 嵌入模型名。"""
        return self._cfg("default.embed_model", default="nomic-embed-text-v2-moe")

    @property
    def ui_language(self) -> str:
        """TUI 显示语言。"""
        return self._cfg("default.ui_language", default="zh")

    @property
    def prompt_to_inject(self) -> str | None:
        """需要注入 prompt 的用户指令文件路径。"""
        return self._cfg("default.prompt_to_inject", default=None)

    # ======================== MiniMax API 配置 ========================

    @property
    def minimax_api_key(self) -> str:
        """MiniMax API 密钥。"""
        return self._cfg("default.minimax.api_key", default="")

    @property
    def minimax_base_url(self) -> str:
        """MiniMax API Base URL。"""
        return self._cfg(
            "default.minimax.base_url",
            default="https://api.minimax.com/anthropic/v1",
        )

    # ======================== 底层访问 ========================

    def __call__(self, key: str, default=None):
        return self._cfg(key, default=default)

    def __getitem__(self, key: str):
        return self._cfg(key)


# 全局单例
_settings_instance: Settings | None = None


def get_settings(overrides: dict | None = None) -> Settings:
    """获取 Settings 单例。首次调用时可传入 overrides 覆盖配置。"""
    global _settings_instance
    if _settings_instance is None:
        _settings_instance = Settings(overrides=overrides)
    return _settings_instance

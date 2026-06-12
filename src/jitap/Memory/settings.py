"""
配置模块。

平台路径由 platformdirs 决定。配置加载用 Dynaconf 原生 "first existing wins"：
- 用户目录有 config.toml → 用它
- 没有 → 直接用包里默认（Memory/Config/config.toml）
不再有"自动复制"或"追加 [default.llm] 节"之类的逻辑——Dynaconf 列表加载就够。

`prompt_to_inject` 路径在 get_config() 加载后做一次 post-process：默认
"Memory/Config/user_instruction.md" 是相对 CWD 的字串，wheel 安装后
CWD 不再是包根，解析会失败。fallback 用 importlib.resources 拿包内资源
的绝对路径，让 `Agent/main.py:139` 的 `Path(path).read_text()` 在
任意 CWD 都能读到。
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

from dynaconf import Dynaconf
from platformdirs import user_config_dir, user_data_dir


APP_NAME = "jitap"
PACKAGE_CONFIG = Path(__file__).parent / "Config" / "config.toml"
_PACKAGE_CONFIG_DIR = files("jitap.Memory.Config")  # importlib.resources 拿包内资源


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


def _resolve_prompt_to_inject(cfg: Dynaconf) -> None:
    """默认 prompt_to_inject 是相对 CWD 的字串（"Memory/Config/user_instruction.md"）。
    wheel 安装后 CWD 不是包根，Path(raw).exists() 必为 False。
    这种情况下回退到 importlib.resources 拿到的包内资源绝对路径。
    用户 config.toml 写绝对路径或 JITAP_PROMPT_TO_INJECT env 都能覆盖。
    """
    raw = cfg.get("prompt_to_inject", "")
    if not raw:
        return
    p = Path(raw)
    if p.is_absolute() and p.exists():
        return  # 用户给了有效绝对路径
    if p.exists():
        return  # 当前 CWD 下能解析到（源码树直跑），不强行改
    # fallback：包内资源
    try:
        resource = _PACKAGE_CONFIG_DIR / p.name
        if resource.is_file():
            cfg.set("prompt_to_inject", str(resource))
    except Exception:
        pass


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
        _resolve_prompt_to_inject(_cfg)
    return _cfg

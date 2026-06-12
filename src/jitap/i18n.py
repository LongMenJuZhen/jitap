"""轻量级 i18n：用 key → dict 查表，运行时切换语言。

locale 文件放 `locales/<lang>.py`，每个文件是 `MESSAGES: dict[str, str]`。

用法：
    from jitap.i18n import t
    notify(t("script.saved", title="foo"))

    from jitap.i18n import set_lang
    set_lang("en")

占位符语法：Python str.format。例："已删除 {n} 个" → "Deleted {n}"
"""


from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_LOCALES_DIR = Path(__file__).parent / "locales"
_DEFAULT_LANG = "zh"
_current_lang: str = _DEFAULT_LANG
_lock = threading.Lock()
_cache: dict[str, dict[str, str]] = {}


def _load_locale(lang: str) -> dict[str, str]:
    """加载一个 locale 文件，缓存。"""
    if lang in _cache:
        return _cache[lang]
    path = _LOCALES_DIR / f"{lang}.py"
    if not path.exists():
        logger.warning("locale file not found: %s", path)
        _cache[lang] = {}
        return {}
    try:
        ns: dict[str, Any] = {}
        exec(path.read_text(encoding="utf-8"), ns)
        msgs = ns.get("MESSAGES", {})
        if not isinstance(msgs, dict):
            msgs = {}
        _cache[lang] = msgs
        return msgs
    except Exception as e:
        logger.error("加载 locale %s 失败: %s", lang, e)
        _cache[lang] = {}
        return {}


def set_lang(lang: str) -> None:
    """切换当前语言。同时预热 cache。"""
    global _current_lang
    with _lock:
        _current_lang = lang
        _load_locale(lang)  # 预热


def get_lang() -> str:
    """当前语言。"""
    return _current_lang


def t(key: str, **kwargs: Any) -> str:
    """翻译 key，找不到时返回 key 本身（方便定位漏译）。"""
    msgs = _load_locale(_current_lang)
    template = msgs.get(key)
    if template is None or template == "":
        # 退化到默认语言
        if _current_lang != _DEFAULT_LANG:
            msgs = _load_locale(_DEFAULT_LANG)
            template = msgs.get(key)
    if template is None or template == "":
        return key
    if not kwargs:
        return template
    try:
        return template.format(**kwargs)
    except Exception as e:
        logger.warning("i18n 格式化失败 %r: %s", key, e)
        return template


def available_langs() -> list[str]:
    """列出已安装的语言。"""
    if not _LOCALES_DIR.exists():
        return [_DEFAULT_LANG]
    out = []
    for p in _LOCALES_DIR.glob("*.py"):
        if p.stem != "__init__":
            out.append(p.stem)
    return sorted(out)

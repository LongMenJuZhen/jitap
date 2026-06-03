"""
ScriptHistory 模块 — 脚本历史的持久化管理。

设计：
- 每个脚本存一个 .py 文件在 {data_dir}/Scripts/ 下
- 元数据以 docstring 形式写在文件开头
- 脚本与用户 prompt 一一对应
- 重名处理：标题冲突 → 加日期 → 加数字后缀
- 检索：语义相似度（向量库）+ 使用次数（log 加权）
"""

from __future__ import annotations

import hashlib
import math
import re
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


# ======================== 排序权重 ========================
# 最终得分 = 语义相似度 × SIMILARITY_WEIGHT + log(使用次数+1) × USE_COUNT_WEIGHT
SIMILARITY_WEIGHT = 0.7
USE_COUNT_WEIGHT = 0.3


@dataclass
class Script:
    """单个脚本对象，元数据存在文件开头注释里。"""
    title: str
    code: str
    prompt: str = ""
    use_count: int = 0
    python_version: str = ""
    created_at: str = ""
    file_path: Path = Path("")

    def to_docstring(self) -> str:
        """生成脚本开头的元数据 docstring（用于写入文件）。"""
        meta = (
            f'"""\n'
            f'# jitap-script: {self.title}\n'
            f'# prompt: {self.prompt}\n'
            f'# use_count: {self.use_count}\n'
            f'# python_version: {self.python_version}\n'
            f'# created_at: {self.created_at or datetime.now().isoformat()}\n'
            f'"""\n\n'
        )
        return meta + self.code

    @classmethod
    def from_file(cls, path: Path) -> "Script | None":
        """从 .py 文件解析出 Script 对象。"""
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            try:
                text = path.read_text(encoding="gbk")
            except Exception:
                return None

        meta = {}
        code_lines = []
        in_docstring = False

        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith('"""') and not in_docstring:
                in_docstring = True
                if stripped.count('"""') >= 2 and stripped.endswith('"""') and len(stripped) > 6:
                    inner = stripped[3:-3].strip()
                    in_docstring = False
                    for l in inner.splitlines():
                        l = l.strip()
                        if l.startswith("#"):
                            parts = l[1:].split(":", 1)
                            if len(parts) == 2:
                                meta[parts[0].strip()] = parts[1].strip()
                    continue
            if in_docstring and stripped.startswith("# "):
                parts = stripped[2:].split(":", 1)
                if len(parts) == 2:
                    meta[parts[0].strip()] = parts[1].strip()
                continue
            if in_docstring and stripped.startswith('"""'):
                in_docstring = False
                continue
            code_lines.append(line)

        title = meta.get("jitap-script", path.stem)
        return cls(
            title=title,
            code="\n".join(code_lines),
            prompt=meta.get("prompt", ""),
            use_count=int(meta.get("use_count", 0)),
            python_version=meta.get("python_version", ""),
            created_at=meta.get("created_at", ""),
            file_path=path,
        )


class ScriptHistory:
    """脚本执行历史的持久化管理。"""

    def __init__(self, scripts_dir: Path | None = None, vdb=None):
        from Memory.settings import get_settings
        settings = get_settings()

        self.scripts_dir: Path = scripts_dir or settings.scripts_dir
        self.scripts_dir.mkdir(parents=True, exist_ok=True)

        self._cache: dict[str, Script] = {}           # filename -> Script
        self._title_index: dict[str, list[str]] = {}  # title -> [filenames]
        self._loaded = False

        # 向量库：语义检索用。允许外部传入以共享同一实例
        if vdb is not None:
            self._vdb = vdb
        else:
            from Memory.lib import ScriptVDB
            self._vdb = ScriptVDB()

    # ======================== 内部 ========================

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        self._cache.clear()
        self._title_index.clear()
        for f in self.scripts_dir.glob("*.py"):
            script = Script.from_file(f)
            if script is None:
                continue
            self._cache[f.name] = script
            self._title_index.setdefault(script.title, []).append(f.name)
        self._loaded = True

    def _make_filename(self, title: str) -> str:
        """生成不重复的文件名。重名 → 加日期 → 加数字后缀。"""
        base = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", title)[:50]
        candidates = list(self._title_index.keys())
        filename = base + ".py"

        if not (self.scripts_dir / filename).exists() and filename not in self._cache:
            return filename

        # 加日期
        date_str = datetime.now().strftime("%Y%m%d")
        filename = f"{base}_{date_str}.py"
        if not (self.scripts_dir / filename).exists() and filename not in self._cache:
            return filename

        # 加数字后缀
        for i in range(1, 1000):
            filename = f"{base}_{date_str}_{i}.py"
            if not (self.scripts_dir / filename).exists() and filename not in self._cache:
                return filename

        # 兜底：加 UUID 片段
        return f"{base}_{uuid.uuid4().hex[:6]}.py"

    def _get_python_version(self) -> str:
        """获取当前 Python 版本要求字符串。"""
        return f">={sys.version_info.major}.{sys.version_info.minor}"

    # ======================== 公开 API ========================

    def get_related_history(self, user_query: str) -> list[Script]:
        """
        根据用户 prompt 检索相关历史脚本。

        排序策略：
        - 无查询：按使用次数倒序
        - 有查询：语义相似度 × 0.7 + log(使用次数+1) × 0.3
        """
        self._ensure_loaded()

        if not user_query.strip():
            return sorted(self._cache.values(), key=lambda s: s.use_count, reverse=True)

        # 1. 语义检索：取候选集（多取一些）
        try:
            sim_results = self._vdb.search(user_query, top_k=max(20, len(self._cache)))
        except Exception as e:
            print(f"[!] 向量检索失败，fallback 到关键词匹配: {e}")
            return self._keyword_search(user_query)

        if not sim_results:
            return self._keyword_search(user_query)

        # 2. 把距离转换成相似度（距离越小越相似，转换到 0~1）
        # Chroma 距离是 L2，越接近 0 越相似。用 1/(1+dist) 归一化
        sim_scores = {
            sid: 1.0 / (1.0 + dist)
            for sid, dist in sim_results
        }

        # 3. 混合得分
        scored = []
        for filename, script in self._cache.items():
            sim = sim_scores.get(filename, 0.0)
            use_score = math.log(script.use_count + 1)
            final = sim * SIMILARITY_WEIGHT + use_score * USE_COUNT_WEIGHT
            if final > 0:
                scored.append((final, script))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [s for _, s in scored]

    def _keyword_search(self, user_query: str) -> list[Script]:
        """关键词匹配 fallback。"""
        keywords = set(user_query.lower().split())
        scored = []
        for script in self._cache.values():
            text = f"{script.title} {script.prompt} {script.code}".lower()
            score = sum(1 for kw in keywords if kw in text)
            if score > 0:
                scored.append((score, script))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [s for _, s in scored]

    def _index_to_vdb(self, script: Script) -> None:
        """把脚本内容（标题+prompt+代码）写入向量库。"""
        text = f"{script.title}\n{script.prompt}\n{script.code}"
        self._vdb.upsert(
            script_id=script.file_path.name,
            text=text,
            metadata={
                "script_id": script.file_path.name,
                "title": script.title,
                "use_count": script.use_count,
            },
        )

    def save_script(self, title: str, code: str, prompt: str = "") -> Script:
        """保存一个新脚本，返回 Script 对象。同时写入向量库。"""
        self._ensure_loaded()

        script = Script(
            title=title,
            code=code,
            prompt=prompt,
            use_count=0,
            python_version=self._get_python_version(),
            created_at=datetime.now().isoformat(),
        )

        filename = self._make_filename(title)
        file_path = self.scripts_dir / filename
        file_path.write_text(script.to_docstring(), encoding="utf-8")

        script.file_path = file_path
        self._cache[filename] = script
        self._title_index.setdefault(title, []).append(filename)

        # 同步到向量库
        try:
            self._index_to_vdb(script)
        except Exception as e:
            print(f"[!] 写入向量库失败: {e}")

        return script

    def increment_use(self, file_path: Path | str) -> None:
        """将指定脚本的使用次数 +1，并更新文件头和向量库。"""
        self._ensure_loaded()
        path = Path(file_path)
        if not path.exists():
            return

        key = path.name
        if key not in self._cache:
            script = Script.from_file(path)
            if script is None:
                return
            self._cache[key] = script
            self._title_index.setdefault(script.title, []).append(key)

        script = self._cache[key]
        script.use_count += 1
        file_path = Path(script.file_path)
        file_path.write_text(script.to_docstring(), encoding="utf-8")

        # 同步到向量库（use_count 变化）
        try:
            self._index_to_vdb(script)
        except Exception as e:
            print(f"[!] 更新向量库失败: {e}")

    def get_all(self) -> list[Script]:
        """返回所有脚本，按使用次数倒序。"""
        self._ensure_loaded()
        return sorted(self._cache.values(), key=lambda s: s.use_count, reverse=True)

    def remove_script(self, file_path: Path | str) -> bool:
        """删除指定脚本文件，同时删除向量库中的索引。"""
        self._ensure_loaded()
        path = Path(file_path)
        if not path.exists():
            return False

        key = path.name
        script = self._cache.pop(key, None)
        if script:
            titles = self._title_index.get(script.title, [])
            if key in titles:
                titles.remove(key)

        path.unlink(missing_ok=True)

        # 同步删除向量库
        try:
            self._vdb.delete(key)
        except Exception as e:
            print(f"[!] 删除向量库索引失败: {e}")

        return True

    def find_by_prompt(self, prompt: str) -> Script | None:
        """精确匹配 prompt（哈希比较），返回唯一脚本。"""
        self._ensure_loaded()
        prompt_hash = hashlib.sha256(prompt.encode()).hexdigest()[:16]
        for script in self._cache.values():
            ph = hashlib.sha256(script.prompt.encode()).hexdigest()[:16]
            if ph == prompt_hash:
                return script
        return None

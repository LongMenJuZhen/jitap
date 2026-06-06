"""
预制脚本。

首次启动、脚本库为空时注入。标题短好记，方便手输。
"""

from __future__ import annotations

SEED_SCRIPTS: list[dict] = [
    {
        "title": "列出当前目录",
        "prompt": "列出当前目录的文件",
        "hotkey": "列当",
        "code": (
            "import os\n"
            "from pathlib import Path\n"
            "\n"
            "cwd = Path.cwd()\n"
            "print(f\"📁 当前目录: {cwd}\\n\")\n"
            "items = sorted(cwd.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))\n"
            "for p in items:\n"
            "    if p.is_dir():\n"
            "        marker = \"📂\"\n"
            "        size = \"-\"\n"
            "    else:\n"
            "        marker = \"📄\"\n"
            "        try:\n"
            "            size = f\"{p.stat().st_size:>8} B\"\n"
            "        except OSError:\n"
            "            size = \"     ?  B\"\n"
            "    print(f\"  {marker} {p.name:<40}  {size}\")\n"
            "print(f\"\\n共 {len(items)} 项\")\n"
        ),
    },
    {
        "title": "查看磁盘使用",
        "prompt": "查看当前盘的使用情况",
        "hotkey": "查盘",
        "code": (
            "import shutil\n"
            "from pathlib import Path\n"
            "\n"
            "total, used, free = shutil.disk_usage(Path.cwd().anchor or \".\")\n"
            "g = 1024 ** 3\n"
            "print(\"💾 磁盘使用情况\")\n"
            "print(f\"  总计: {total / g:6.2f} GB\")\n"
            "print(f\"  已用: {used / g:6.2f} GB\")\n"
            "print(f\"  剩余: {free / g:6.2f} GB\")\n"
            "print(f\"  使用率: {used / total * 100:5.1f}%\")\n"
        ),
    },
    {
        "title": "显示系统信息",
        "prompt": "显示当前操作系统和 Python 信息",
        "hotkey": "系统",
        "code": (
            "import platform\n"
            "import sys\n"
            "from datetime import datetime\n"
            "\n"
            "print(\"🖥️  系统信息\")\n"
            "print(f\"  系统:   {platform.system()} {platform.release()}\")\n"
            "print(f\"  架构:   {platform.machine()}\")\n"
            "print(f\"  Python: {sys.version.split()[0]}\")\n"
            "print(f\"  路径:   {sys.executable}\")\n"
            "print(f\"  主机:   {platform.node()}\")\n"
            "print(f\"  时间:   {datetime.now():%Y-%m-%d %H:%M:%S}\")\n"
        ),
    },
    {
        "title": "查找大文件",
        "prompt": "在当前目录里找最大的 10 个文件",
        "hotkey": "大文",
        "code": (
            "import os\n"
            "from pathlib import Path\n"
            "\n"
            "root = Path(\".\")\n"
            "print(\"🔍 扫描中...（可能较慢）\")\n"
            "files = []\n"
            "for p in root.rglob(\"*\"):\n"
            "    if not p.is_file():\n"
            "        continue\n"
            "    try:\n"
            "        size = p.stat().st_size\n"
            "    except OSError:\n"
            "        continue\n"
            "    files.append((size, p))\n"
            "files.sort(reverse=True)\n"
            "print(\"\\n📦 最大的 10 个文件：\")\n"
            "for size, p in files[:10]:\n"
            "    mb = size / (1024 * 1024)\n"
            "    print(f\"  {mb:7.2f} MB  {p}\")\n"
        ),
    },
    {
        "title": "统计代码行数",
        "prompt": "统计当前目录的代码总行数",
        "hotkey": "统行",
        "code": (
            "from pathlib import Path\n"
            "\n"
            "EXTS = {\".py\", \".js\", \".ts\", \".tsx\", \".jsx\", \".go\", \".rs\", \".java\", \".c\", \".cpp\", \".h\", \".hpp\", \".md\", \".toml\", \".json\", \".yaml\", \".yml\"}\n"
            "root = Path(\".\")\n"
            "total = 0\n"
            "per_ext: dict[str, int] = {}\n"
            "for p in root.rglob(\"*\"):\n"
            "    if not p.is_file() or p.suffix.lower() not in EXTS:\n"
            "        continue\n"
            "    try:\n"
            "        n = sum(1 for _ in p.open(\"rb\"))\n"
            "    except OSError:\n"
            "        continue\n"
            "    total += n\n"
            "    per_ext[p.suffix.lower()] = per_ext.get(p.suffix.lower(), 0) + n\n"
            "print(\"📊 代码行数统计\")\n"
            "for ext, n in sorted(per_ext.items(), key=lambda x: -x[1]):\n"
            "    print(f\"  {ext:<8} {n:>8}\")\n"
            "print(f\"  {'合计':<8} {total:>8}\")\n"
        ),
    },
    {
        "title": "查看环境变量",
        "prompt": "列出常见的环境变量",
        "hotkey": "查环",
        "code": (
            "import os\n"
            "from pathlib import Path\n"
            "\n"
            "print(\"🌍 常见环境变量\")\n"
            "for k in [\"PATH\", \"HOME\", \"USER\", \"USERNAME\", \"SHELL\", \"LANG\", \"PWD\", \"VIRTUAL_ENV\", \"JITAP_DATA_DIR\", \"JITAP_CONFIG_DIR\"]:\n"
            "    v = os.environ.get(k)\n"
            "    if v is None:\n"
            "        continue\n"
            "    if k == \"PATH\":\n"
            "        v = f\"({len(v.split(os.pathsep))} 项)\"\n"
            "    elif len(v) > 80:\n"
            "        v = v[:77] + \"...\"\n"
            "    print(f\"  {k:<22} {v}\")\n"
            "print(f\"\\n  CWD = {Path.cwd()}\")\n"
        ),
    },
]

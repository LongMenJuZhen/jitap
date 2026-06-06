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
            "print(f\"\U0001f4c1 \u5f53\u524d\u76ee\u5f55: {cwd}\\n\")\n"
            "items = sorted(cwd.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))\n"
            "for p in items:\n"
            "    if p.is_dir():\n"
            "        marker = \"\U0001f4c2\"\n"
            "        size = \"-\"\n"
            "    else:\n"
            "        marker = \"\U0001f4c4\"\n"
            "        try:\n"
            "            size = f\"{p.stat().st_size:>8} B\"\n"
            "        except OSError:\n"
            "            size = \"     ?  B\"\n"
            "    print(f\"  {marker} {p.name:<40}  {size}\")\n"
            "print(f\"\\n\u5171 {len(items)} \u9879\")\n"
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
            "print(\"\U0001f4be \u78c1\u76d8\u4f7f\u7528\u60c5\u51b5\")\n"
            "print(f\"  \u603b\u8ba1: {total / g:6.2f} GB\")\n"
            "print(f\"  \u5df2\u7528: {used / g:6.2f} GB\")\n"
            "print(f\"  \u5269\u4f59: {free / g:6.2f} GB\")\n"
            "print(f\"  \u4f7f\u7528\u7387: {used / total * 100:5.1f}%\")\n"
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
            "print(\"\U0001f5a5\ufe0f  \u7cfb\u7edf\u4fe1\u606f\")\n"
            "print(f\"  \u7cfb\u7edf:   {platform.system()} {platform.release()}\")\n"
            "print(f\"  \u67b6\u6784:   {platform.machine()}\")\n"
            "print(f\"  Python: {sys.version.split()[0]}\")\n"
            "print(f\"  \u8def\u5f84:   {sys.executable}\")\n"
            "print(f\"  \u4e3b\u673a:   {platform.node()}\")\n"
            "print(f\"  \u65f6\u95f4:   {datetime.now():%Y-%m-%d %H:%M:%S}\")\n"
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
            "print(\"\U0001f50d \u626b\u63cf\u4e2d...\uff08\u53ef\u80fd\u8f83\u6162\uff09\")\n"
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
            "print(\"\\n\U0001f4e6 \u6700\u5927\u7684 10 \u4e2a\u6587\u4ef6\uff1a\")\n"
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
            "per_ext = {}\n"
            "for p in root.rglob(\"*\"):\n"
            "    if not p.is_file() or p.suffix.lower() not in EXTS:\n"
            "        continue\n"
            "    try:\n"
            "        n = sum(1 for _ in p.open(\"rb\"))\n"
            "    except OSError:\n"
            "        continue\n"
            "    total += n\n"
            "    per_ext[p.suffix.lower()] = per_ext.get(p.suffix.lower(), 0) + n\n"
            "print(\"\U0001f4ca \u4ee3\u7801\u884c\u6570\u7edf\u8ba1\")\n"
            "for ext, n in sorted(per_ext.items(), key=lambda x: -x[1]):\n"
            "    print(f\"  {ext:<8} {n:>8}\")\n"
            "print(f\"  {'\u5408\u8ba1':<8} {total:>8}\")\n"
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
            "print(\"\U0001f30d \u5e38\u89c1\u73af\u5883\u53d8\u91cf\")\n"
            "for k in [\"PATH\", \"HOME\", \"USER\", \"USERNAME\", \"SHELL\", \"LANG\", \"PWD\", \"VIRTUAL_ENV\", \"JITAP_DATA_DIR\", \"JITAP_CONFIG_DIR\"]:\n"
            "    v = os.environ.get(k)\n"
            "    if v is None:\n"
            "        continue\n"
            "    if k == \"PATH\":\n"
            "        v = f\"({len(v.split(os.pathsep))} \u9879)\"\n"
            "    elif len(v) > 80:\n"
            "        v = v[:77] + \"...\"\n"
            "    print(f\"  {k:<22} {v}\")\n"
            "print(f\"\\n  CWD = {Path.cwd()}\")\n"
        ),
    },
    {
        "title": "查找重复文件",
        "prompt": "在当前目录找内容重复的文件",
        "hotkey": "重文",
        "code": (
            "import hashlib\n"
            "from pathlib import Path\n"
            "from collections import defaultdict\n"
            "\n"
            "def sha1(p):\n"
            "    h = hashlib.sha1()\n"
            "    with p.open('rb') as f:\n"
            "        for chunk in iter(lambda: f.read(65536), b''):\n"
            "            h.update(chunk)\n"
            "    return h.hexdigest()\n"
            "\n"
            "buckets = defaultdict(list)\n"
            "for p in Path('.').rglob('*'):\n"
            "    if not p.is_file():\n"
            "        continue\n"
            "    try:\n"
            "        buckets[sha1(p)].append(p)\n"
            "    except OSError:\n"
            "        continue\n"
            "\n"
            "dupes = {h: paths for h, paths in buckets.items() if len(paths) > 1}\n"
            "if not dupes:\n"
            "    print('\U0001f389 \u6ca1\u6709\u91cd\u590d\u6587\u4ef6')\n"
            "else:\n"
            "    print(f'\U0001f4a5 \u53d1\u73b0 {len(dupes)} \u7ec4\u91cd\u590d\uff1a')\n"
            "    for paths in dupes.values():\n"
            "        for p in paths:\n"
            "            print(f'  {p}')\n"
            "        print('---')\n"
        ),
    },
    {
        "title": "下载文件",
        "prompt": "从 URL 下载文件",
        "hotkey": "下载",
        "code": (
            "import sys\n"
            "import urllib.request\n"
            "from pathlib import Path\n"
            "\n"
            "if len(sys.argv) < 2:\n"
            "    print('\u7528\u6cd5: python down.py <url> [\u4fdd\u5b58\u540d]')\n"
            "    sys.exit(1)\n"
            "url = sys.argv[1]\n"
            "name = sys.argv[2] if len(sys.argv) > 2 else url.split('/')[-1] or 'download.bin'\n"
            "out = Path(name)\n"
            "try:\n"
            "    req = urllib.request.Request(url, headers={'User-Agent': 'jitap/0.1'})\n"
            "    with urllib.request.urlopen(req, timeout=60) as resp, out.open('wb') as f:\n"
            "        total = int(resp.headers.get('Content-Length', 0))\n"
            "        done = 0\n"
            "        while True:\n"
            "            chunk = resp.read(65536)\n"
            "            if not chunk:\n"
            "                break\n"
            "            f.write(chunk)\n"
            "            done += len(chunk)\n"
            "            if total:\n"
            "                pct = done * 100 / total\n"
            "                print(f'\\r  {pct:5.1f}%  {done // 1024} KB', end='')\n"
            "    print(f'\\n\U0001f4be \u5df2\u4e0b\u8f7d\u5230 {out} ({done} \u5b57\u8282)')\n"
            "except Exception as e:\n"
            "    print(f'\u4e0b\u8f7d\u5931\u8d25: {e}', file=sys.stderr)\n"
            "    sys.exit(1)\n"
        ),
    },
    {
        "title": "简易 HTTP 服务器",
        "prompt": "在当前目录起一个简单的 HTTP 服务器",
        "hotkey": "服务",
        "code": (
            "import http.server\n"
            "import socketserver\n"
            "import sys\n"
            "\n"
            "PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8000\n"
            "Handler = http.server.SimpleHTTPRequestHandler\n"
            "with socketserver.TCPServer(('', PORT), Handler) as httpd:\n"
            "    print(f'\U0001f310 http://localhost:{PORT}')\n"
            "    print('\u6309 Ctrl+C \u505c\u6b62')\n"
            "    try:\n"
            "        httpd.serve_forever()\n"
            "    except KeyboardInterrupt:\n"
            "        print('\\n\U0001f44b \u5df2\u505c\u6b62')\n"
        ),
    },
    {
        "title": "字数统计",
        "prompt": "统计文本文件的字数",
        "hotkey": "字数",
        "code": (
            "import sys\n"
            "from pathlib import Path\n"
            "\n"
            "files = sys.argv[1:] or [str(p) for p in Path('.').rglob('*.md')][:5]\n"
            "total = 0\n"
            "for f in files:\n"
            "    p = Path(f)\n"
            "    if not p.is_file():\n"
            "        continue\n"
            "    try:\n"
            "        text = p.read_text(encoding='utf-8', errors='replace')\n"
            "    except OSError:\n"
            "        continue\n"
            "    chars = len(text)\n"
            "    words = len(text.split())\n"
            "    lines = text.count(chr(10)) + 1\n"
            "    total += chars\n"
            "    print(f'  {p.name:<40}  \u884c {lines:>4}  \u8bcd {words:>5}  \u5b57 {chars:>6}')\n"
            "print(f'\\n\u5408\u8ba1\uff1a{total} \u5b57')\n"
        ),
    },
]

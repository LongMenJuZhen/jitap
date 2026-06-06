"""
jitap 主入口。

启动 TUI，接受用户指令，调用 Agent 生成/匹配脚本，
最终执行或编辑脚本。
"""

from __future__ import annotations

import sys

from TUI.main import JitapApp


def main() -> None:
    """启动 jitap TUI。"""
    # 启动前检查 ollama（不阻塞，没装好也能进 TUI 看状态条）
    from utils import check_ollama
    ok, msg = check_ollama()
    if not ok:
        print(f"[!] {msg}", file=sys.stderr)
        print("[!] 进入 TUI 后仍可在状态条查看。按 Ctrl+C 退出。", file=sys.stderr)
        import time
        time.sleep(2)

    app = JitapApp()
    app.run()


if __name__ == "__main__":
    main()

"""
jitap 主入口。

启动 TUI，接受用户指令，调用 Agent 生成/匹配脚本，
最终执行或编辑脚本。
"""

from __future__ import annotations


def main() -> None:
    """启动 jitap TUI。"""
    from jitap.TUI.main import JitapApp
    app = JitapApp()
    app.run()


if __name__ == "__main__":
    main()

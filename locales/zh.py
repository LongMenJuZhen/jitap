"""中文 locale。key 用点分命名空间。"""


MESSAGES = {
    # ===== 启动 / 状态 =====
    "status.phase.input": "INPUT",
    "status.phase.review": "REVIEW",
    "status.phase.exec": "EXEC",
    "status.agent.loading": "⏳ agent",
    "status.agent.ok": "✓ agent",
    "status.agent.err": "✗ agent",
    "status.ollama.checking": "… ollama",
    "status.ollama.ok": "✓ ollama",
    "status.ollama.bad": "✗ ollama",
    "status.ollama.unchecked": "? ollama",
    "status.scripts.count": "{n} 📚",

    # ===== 输入框 placeholder / 提示 =====
    "input.placeholder": "输入你想让 AI 帮你做的事，敲几个首字母可调用历史脚本...",

    # ===== 通用操作 =====
    "common.cancel": "已取消",
    "common.failed": "{action}失败：{err}",
    "common.not_found": "没找到匹配「{arg}」的脚本",
    "common.no_arg": "用法: {cmd} <参数>",
    "common.empty": "（空）",

    # ===== 斜杠命令描述 =====
    "cmd.no_arg_usage": "Usage: {cmd} <args>",
    "cmd.help.title": "📋 斜杠命令：",
    "cmd.list.desc": "打开脚本浏览器（= Ctrl+B）",
    "cmd.find.desc": "在标题/描述中搜索（-c 搜代码）",
    "cmd.recent.desc": "最近用过的 10 个",
    "cmd.fav.desc": "收藏的脚本（/bookmarks 同义）",
    "cmd.top.desc": "最常用 Top 10",
    "cmd.stats.desc": "统计信息",
    "cmd.run.desc": "按快捷键直接执行",
    "cmd.delete.desc": "按标题前缀或快捷键删除（要确认）",
    "cmd.untag.desc": "清除脚本的快捷键（/unmark 同义）",
    "cmd.dup.desc": "复制脚本（标题加 (副本) 后缀）",
    "cmd.rename.desc": "重命名当前选中的脚本",
    "cmd.clean.desc": "清空 exec.log（要确认）",
    "cmd.log.desc": "最近 N 条执行日志（/log N 也行）",
    "cmd.docs.desc": "显示 README 头部",
    "cmd.diag.desc": "健康检查",
    "cmd.version.desc": "显示版本",
    "cmd.about.desc": "显示信息",
    "cmd.theme.desc": "切换亮/暗",
    "cmd.clear.desc": "清空输入框",
    "cmd.help.desc": "斜杠命令帮助",

    # ===== 按钮标签 =====
    "btn.run": "✅ 执行 [Y]",
    "btn.edit": "✏️ 编辑 [E]",
    "btn.save": "💾 保存到历史",

    # ===== Hotkey Modal =====
    "hotkey.title": "💡 脚本使用频繁",
    "hotkey.body": "「{title}」已被使用 {count} 次。为它设置一个快捷键，下次敲几个字母就能直接调用。",
    "hotkey.suggest": "建议：[b]{suggested}[/b]（可改）",
    "hotkey.placeholder": "快捷键",
    "hotkey.ok": "✅ 确认 [Enter]",
    "hotkey.skip": "⏭ 跳过",
    "hotkey.later": "🚪 以后再说",
    "hotkey.set_ok": "已为「{title}」设置快捷键 [b]{hk}[/b]",
    "hotkey.set_fail": "设置快捷键失败：{err}",
    "hotkey.clear_ok": "已清除快捷键：{title}",
    "hotkey.in_use": "快捷键 [{hk}] 已被「{title}」占用",
    "hotkey.fav_set": "⭐ 已收藏：{title}",
    "hotkey.fav_unset": "☆ 取消收藏：{title}",

    # ===== Welcome Modal =====
    "welcome.title": "👋 欢迎使用 jitap",
    "welcome.body1": "在下方输入框用中文描述要做的事，AI 会帮你写脚本。",
    "welcome.body2": "📚 脚本会自动保存到历史库；用得多了会弹出快捷键建议。",
    "welcome.body3": "🔖 设了快捷键的脚本敲几个字母就能直接调出。",
    "welcome.shortcuts_title": "基本键位：",
    "welcome.shortcut_line": "  ↑/↓ 选候选    Enter 确认    Y 执行    E 编辑    S 保存",
    "welcome.shortcut_line2": "  Ctrl+B 浏览器    Ctrl+Q 退出    ? 帮助    / 命令",
    "welcome.hint": "（这个弹窗只显示一次。下次直接输入就行）",
    "welcome.ok": "🚪 好的，开始 [Enter]",

    # ===== Confirm Modal =====
    "common.ok": "✅ 确认",
    "common.no": "❌ 取消",

    # ===== 状态条 / 通用消息 =====
    "seed.injected": "已注入 {n} 个预制脚本到历史库",
    "seed.injected_fail": "注入预制脚本失败：{err}",
    "seed.embed_warn": "⚠️ 预制脚本已存，但向量搜索暂不可用：{err}",
    "seed.reinjected": "已重新注入 {n} 个预制脚本",
    "ollama.warn": "ollama 未就绪：{msg}",

    # ===== /list / 浏览器 =====
    "browser.delete.confirm": "删除「{title}」？",
    "browser.deleted": "已删除：{title}",
    "browser.delete_fail": "删除失败：{err}",
    "browser.fav_op_fail": "操作失败",

    # ===== /recent / /fav / /top / /stats =====
    "recent.empty": "（暂无最近用过的脚本）",
    "recent.title": "📅 最近用过的脚本：",
    "recent.line": "  {title}{hk}  ({date})",
    "fav.empty": "（暂无收藏脚本，按 Ctrl+B 在浏览器里按 F 收藏）",
    "fav.title": "⭐ 收藏的脚本：",
    "fav.line": "  {title}{hk}  (用了 {n} 次)",
    "top.title": "🏆 最常用脚本：",
    "top.line": "  {i:2}. {star} {title}{hk}  (用了 {n} 次)",
    "top.empty": "（暂无脚本）",
    "stats.summary": "📊 统计：{total} 个脚本 / {favs} 收藏 / {hk} 快捷键 / {used} 总使用次数",

    # ===== /find =====
    "find.no_code_match": "代码里没有「{kw}」",
    "find.code_title": "🔎 代码里含「{kw}」的 {n} 个：",
    "find.no_match": "没找到匹配「{kw}」的脚本",
    "find.title": "🔍 搜索「{kw}」找到 {n} 个：",
    "find.result_line": "  {title}{hk}",

    # ===== /run =====
    "run.no_hk": "没有快捷键为 [{hk}] 的脚本",

    # ===== /clean =====
    "clean.no_log": "exec.log 不存在",
    "clean.confirm": "清空 exec.log（{size:.1f} KB）？",
    "clean.done": "已清空 exec.log（{size:.1f} KB）",
    "clean.fail": "清空失败：{err}",

    # ===== /delete =====
    "delete.confirm": "删除 {n} 个脚本？\\n{titles}",
    "delete.done": "已删除 {n} 个脚本：{titles}",
    "delete.fail": "删除失败：{err}",

    # ===== /untag =====
    "untag.cleared": "已清除「{title}」的快捷键",
    "untag.fail": "清除失败",

    # ===== /dup =====
    "dup.done": "已复制为「{title}」",

    # ===== /rename =====
    "rename.no_sel": "请先选个脚本（从候选或 Ctrl+B）",
    "rename.not_in_history": "脚本不在历史中",
    "rename.done": "已重命名为：{title}",
    "rename.fail": "重命名失败：{err}",

    # ===== /export / /import =====
    "export.empty": "（脚本库为空，无可导出）",
    "export.done": "已导出 {n} 个脚本到 {path}",
    "export.fail": "导出失败: {err}",
    "import.no_file": "找不到文件: {path}",
    "import.done": "已从 {path} 导入 {n} 个脚本",
    "import.fail": "导入失败：{err}",

    # ===== /history =====
    "history.empty": "（执行日志为空）",

    # ===== /seed =====
    "seed.reinject_fail": "重新注入预制脚本失败：{err}",

    # ===== /theme =====
    "theme.toggled": "主题: {mode}",
    "theme.dark": "暗",
    "theme.light": "亮",

    # ===== /version / /about =====
    "version.line": "📦 jitap {ver}  (TUI 脚本生成与沙盒)",
    "about.line1": "jitap — 终端脚本生成与调用器",
    "about.line2": "· Python 3.14 + Textual + Ollama/Anthropic",
    "about.line3": "· 本地向量库记住你的脚本历史",
    "about.line4": "· 源码: 本机 jitap 文件夹",

    # ===== /diag =====
    "diag.title": "📊 健康检查：",
    "diag.ollama.running": "✓ 运行中",
    "diag.ollama.not_running": "✗ 未运行",
    "diag.ollama.not_installed": "✗ 未运行 (未安装)",
    "diag.data_dir": "  数据目录:  {path}  {ok}",
    "diag.config_dir": "  配置目录:  {path}  {ok}",
    "diag.llm": "  LLM:       {model} @ {url}",
    "diag.api_key_ok": "✓ 已配置",
    "diag.api_key_missing": "✗ 缺失",
    "diag.agent": "  agent:     {status}",
    "diag.agent.ready": "✓ 就绪",
    "diag.agent.loading": "⏳ 还在加载",
    "diag.lib": "  脚本库:  {total} 个 ({favs} 收藏, {hk} 快捷键)",
    "diag.path_ok": "✓",
    "diag.path_bad": "✗",

    # ===== /docs =====
    "docs.no_readme": "README.md 不存在",
    "docs.read_fail": "读 README 失败：{err}",

    # ===== /log =====
    "log.bad_n": "用法: /log [N]，N 必须是数字（你写的: {arg}）",
    "log.fail": "读日志失败：{err}",

    # ===== /lang =====
    "lang.current": "当前语言: {lang}",
    "lang.switched": "已切换到: {lang}",
    "lang.unknown": "未知语言: {lang}。可选: {langs}",

    # ===== 脚本浏览器 =====
    "browser.title": "📚 脚本浏览器",
    "browser.hint": "↑↓ 选    Enter 用    D 删    F 收藏    H 改 hotkey    Esc 退",

    # ===== 搜索 / 候选 =====
    "search.fail": "搜索历史失败：{err}",
    "candidate.empty": "（暂无相关脚本）",
    "candidate.ai_new": "🤖 叫 AI 写个新的...",

    # ===== 执行 =====
    "exec.running": ">>> 正在执行...",
    "exec.timeout": "⏱ 执行超时 (>30s)",
    "exec.success": "✅ 执行成功",
    "exec.fail_fmt": "❌ 执行失败 (exit {code})",
    "exec.exception": "💥 执行异常: {err}",
    "exec.aborted": "⏹ 已被用户中断",
    "exec.not_running": "没有正在执行的脚本",
    "exec.abort_fail": "中断失败：{err}",
    "exec.summarize.success": "✅ 成功。最后输出：「{out}」",
    "exec.summarize.success_empty": "✅ 成功（无输出）",
    "exec.summarize.fail": "❌ 失败（exit {code}）。错误：「{err}」",
    "exec.summarize.fail_unknown": "❌ 失败（exit {code}）",
    "exec.summarize.deprecation": "⚠️  有 deprecation warning",
    "exec.summarize.traceback": "🐛 检测到 Python traceback",

    # ===== AI 生成 =====
    "ai.generating": "🤖 正在生成脚本（首次加载 agent 可能较慢）...",
    "ai.fail": "生成失败：{err}",
    "ai.new_title": "🤖 新脚本: {q}",

    # ===== 保存 =====
    "save.already": "该脚本已在历史中，无需保存",
    "save.done": "✅ 已保存到历史：{title}",
    "save.fail": "保存失败：{err}",

    # ===== 危险检测 =====
    "danger.title": "⚠️ 检测到 {n} 处可能的危险操作：",
    "danger.item": "  {sev} L{line}: {desc}  ({match})",
    "danger.more": "  ... 还有 {n} 处",
    "danger.severity.high": "🔴",
    "danger.severity.warn": "🟡",
    "danger.confirm_prompt": "代码里有高危操作：{items}\\n确认要执行？",
    "danger.cancelled": "已取消执行",

    # ===== exec.log 写入 =====
    "exec.log.fail": "写日志失败: {err}",

    # ===== Tab 补全 =====
    "tab.complete_to_hk": "补全 → {title}  ([b]{hk}[/b])",
    "tab.complete_to_title": "补全 → {title}",
    "tab.no_match": "（无匹配）",
    "tab.fail": "补全失败：{err}",

    # ===== 退出 / 控制 =====
    "exit.confirm": "再按一次 Ctrl+Q 退出",
    "exec.view_cleared": "已清空执行日志视图（exec.log 文件未动）",

    # ===== 编辑器 =====
    "edit.opened": "✏️ 已在编辑器打开，编辑保存后将自动更新历史",

    # ===== 通用 =====
    "common.thanks": "👋 欢迎使用 jitap",
    "common.unavailable": "（功能不可用）",
    "common.unknown_cmd": "未知命令: /{name}（输入 /help 查看）",
    "common.run_fail": "命令执行失败: {err}",

    # ===== agent =====
    "agent.not_ready": "agent 还在加载，请稍候",
}

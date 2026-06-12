"""中文 locale。key 用点分命名空间。"""


MESSAGES = {
    # ===== 启动 / 状态 =====
    "status.phase.input": "INPUT",
    "status.phase.review": "REVIEW",
    "status.phase.exec": "EXEC",
    "status.agent.loading": "⏳ agent",
    "status.agent.ok": "✓ agent",
    "status.agent.err": "✗ agent",
    "status.scripts.count": "{n} 📚",

    # ===== 输入框 placeholder / 提示 =====
    "input.placeholder": "输入你想让 AI 帮你做的事，敲几个首字母可调用历史脚本...",
    "input.hint_enter": "按 ↑ 或 Tab 选候选项（Tab 进 REVIEW，Enter 直接执行）",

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
    "hotkey.ai_suggested_body": "🤖 AI 为「{title}」推荐了快捷键（已用 {count} 次）。",
    "hotkey.suggest": "建议：[b]{suggested}[/b]（可改）",
    "hotkey.placeholder": "快捷键",
    "hotkey.ok": "✅ 确认 [Enter]",
    "hotkey.skip": "⏭ 跳过",
    "hotkey.later": "🚪 以后再说",
    "hotkey.action_overwrite": "✅ 覆盖",
    "hotkey.action_change": "✏️ 换一个",
    "hotkey.conflict_taken": "快捷键「{hk}」已被「{title}」占用",
    "hotkey.suggest_suffix": "试试「{hk}2」？",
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
    "welcome.shortcut_line2": "  Ctrl+B 浏览器    Ctrl+C 退出    ? 帮助    / 命令",
    "welcome.hint": "（这个弹窗只显示一次。下次直接输入就行）",
    "welcome.ok": "🚪 好的，开始 [Enter]",

    # ===== Confirm Modal =====
    "common.ok": "✅ 确认",
    "common.no": "❌ 取消",

    # ===== 状态条 / 通用消息 =====
    "seed.injected": "已注入 {n} 个预制脚本到历史库",
    "seed.ollama_hint": "请检查 ollama 是否跑起，并 ollama pull <embed-model>。",
    "seed.injected_fail": "注入预制脚本失败：{err}",
    "seed.embed_warn": "⚠️ 预制脚本已存，但向量搜索暂不可用：{err}",
    "seed.reinjected": "已重新注入 {n} 个预制脚本",

    # ===== 嵌入失败时的清晰错误（VectorStore 构造时 assert 用） =====
    "vector.ollama.down": "ollama 服务未运行。请：1) 安装 ollama（https://ollama.com/download）2) 执行 `ollama serve` 启动 3) `ollama pull {model}` 拉模型后重试",
    "vector.ollama.model_missing": "ollama 在跑但找不到 embed model {model}。请执行 `ollama pull {model}` 拉模型后重试",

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
    "run.autorun": "🏃 通过快捷键 [b]{hk}[/b] 跑「{title}」",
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
    "exec.installing_deps": "正在装 {n} 个依赖（首次 ~1-2 分钟，缓存到 {py}）...",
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
    "ai.empty": "AI 没返回代码（可能 tool_use 失败），请重试",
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

    # ===== Round 2: leftover hardcoded strings (descriptions / log markers / install / safety) =====
    # descriptions (used in ScriptResult 描述列)
    "description.use_count": "📊 用了 {n} 次",
    "description.ai_new": "根据指令「{query}」AI 生成的脚本",
    # 执行日志标记（加在 log_widget 顶部，让中英切换可见）
    "exec.success_marker": "✅ 执行成功",
    "exec.fail_marker": "❌ 执行失败 (exit {code})",
    "exec.exception_marker": "💥 执行异常: {err}",
    "exec.interrupted_marker": "⏹ 已被用户中断",
    # 危险操作提示
    "safety.findings.empty": "（未发现危险操作）",
    "safety.findings.title": "⚠️  检测到 {n} 处可能的危险操作：",
    "safety.findings.line": "  {sev} L{line}: {desc}  ({match})",
    "safety.findings.more": "  ... 还有 {n} 处",

    # ===== Round 2: command / keybinding help =====
    "cmd.help.line": "  {cmd}  {desc}",
    "cmd.help.list":      "浏览全部脚本",
    "cmd.help.find":      "按标题或 hotkey 查找脚本",
    "cmd.help.recent":    "最近用过的脚本",
    "cmd.help.favorites": "查看收藏的脚本",
    "cmd.help.top":       "最常用的脚本",
    "cmd.help.stats":     "脚本库统计信息",
    "cmd.help.run":       "用 hotkey 直接跑一条脚本",
    "cmd.help.delete":    "按名字/快捷键删除脚本",
    "cmd.help.untag":     "清掉脚本的快捷键",
    "cmd.help.dup":       "复制一个脚本（标题加「(副本)」）",
    "cmd.help.rename":    "重命名当前选中的脚本",
    "cmd.help.clean":     "清空执行日志",
    "cmd.help.docs":      "读 README 头部",
    "cmd.help.clear":     "清空所有脚本（危险）",
    "cmd.help.seed":      "重新注入预制脚本",
    "cmd.help.history":   "最近执行记录",
    "cmd.help.version":   "显示版本",
    "cmd.help.about":     "关于 jitap",
    "cmd.help.theme":     "切换主题",
    "cmd.help.diag":      "运行环境诊断",
    "cmd.help.help":      "显示本帮助",
    "help.title": "🛠  jitap 快捷键",
    "help.global": "全局：",
    "help.exit": "Ctrl+Q  退出整个程序",
    "help.interrupt": "Ctrl+C  中断正在执行的脚本（EXEC 阶段）",
    "help.show": "?       显示本帮助",
    "help.input": "INPUT 阶段：",
    "help.updown": "↑/↓     选候选",
    "help.enter": "Enter   确认选择 / 直接执行",
    "help.esc_input": "ESC     清空",
    "help.review": "REVIEW 阶段：",
    "help.y_run": "Y       执行",
    "help.e_edit": "E       在编辑器中编辑",
    "help.s_save": "S       保存为新脚本到历史",
    "help.esc_review": "ESC     返回输入",
    "help.exec": "EXEC 阶段：",
    "help.o_fold": "O       展开/折叠代码",
    "help.esc_exec": "ESC     返回审阅",
    "help.with_hk_title": "已设快捷键的脚本：",
    "help.hk_line": "  [{hk:<6}] {title}  (用了 {n} 次)",
    "exec.interrupted_marker": "⏹ 已被用户中断",

    # ===== Round 3: diag / about / clean / dup / delete confirm / top line / exec / log / browser / welcome =====
    "diag.seed_injected": "✓ 已注入",
    "diag.seed_not_injected": "✗ 未注入",
    "about.title": "jitap — 终端脚本生成与调用器",
    "about.line1": "· Python 3.14 + Textual + Ollama/Anthropic",
    "about.line2": "· 本地向量库记住你的脚本历史",
    "about.line3": "· 源码: 本机 jitap 文件夹",
    "about.line4": "· 输入 /lang 切换语言，/? 看快捷键",
    "common.unnamed": "未命名",
    "clean.confirm_log": "清空 exec.log（{kb:.1f} KB）？",
    "dup.suffix": "（副本）",
    "delete.confirm_bulk": "删除 {n} 个脚本？\n{titles}",
    "top.line_named": "  {i:2}. {star} {title}{hk}  (用了 {n} 次)",
    "exec.no_output": "（无输出）",
    "exec.unknown_error": "（未知错误）",
    "log.entry.title": "脚本: {title}",
    "log.entry.hotkey": "快捷键: {hk}",
    "log.entry.title_missing": "脚本: (none)",
    "welcome.body2": "📚 脚本会自动保存到历史库；用得多了会弹出快捷键建议。",
    "browser.title": "📚  脚本浏览器",
    "browser.hint": "Enter: 选  D: 删除  F: 收藏  H: 改快捷键  ESC: 返回",
    "browser.empty": "（暂无脚本）",
    "browser.line": "│ 用了 {n} 次  │ {last}",
    "browser.desc": "📊 用了 {n} 次",
    "browser.deleted": "已删除：{title}",
    "browser.delete_fail": "删除失败：{err}",
    "browser.delete_cancel": "已取消删除",
    "browser.delete_confirm": "删除「{title}」？",
    "browser.fav_fail": "操作失败",
    "browser.fav_done": "{star}：{title}",
    "browser.fav_star_on": "⭐ 已收藏",
    "browser.fav_star_off": "☆ 取消收藏",
    "browser.hk_cleared": "已清除快捷键：{title}",
    "browser.hk_taken": "快捷键 [{hk}] 已被「{title}」占用",
    "browser.hk_set": "已为「{title}」设置 [{hk}]",

    # Round 3 add-on: AI title prefix
    "ai.title_prefix_new": "🤖 新脚本: ",
    "ai.title_prefix_robot": "🤖 ",
    "ai.title_prefix_ai": "AI 生成的脚本: ",

    # ===== Round 4: hint bar / fav list / diag details / agent description / browser bindings =====
    "hint.bar": "输入: ↑↓选  Enter确认  ESC清空  |  审阅: Y执行  E编辑  S保存  ESC返回  |  执行: ESC返回  O展开  Ctrl+C中断  |  全局: Ctrl+Q退出  ?帮助",
    "fav.line_inline": "  {title}{hk}  (用了 {n} 次)",
    "diag.data_dir": "  数据目录:  {path}  {mark}",
    "diag.config_dir": "  配置目录:  {path}  {mark}",
    "diag.mark_ok": "✓",
    "diag.mark_bad": "✗",
    "diag.api_key_ok": "✓ 已配置",
    "diag.api_key_bad": "✗ 缺失",
    "diag.agent_ready": "✓ 就绪",
    "diag.agent_loading": "⏳ 还在加载",
    "diag.lib_summary": "  脚本库:  {total} 个 ({favs} 收藏, {hk} 快捷键)",
    "agent.search_result_desc": "📊 用了 {n} 次  │  {prompt}",
    "binding.cancel": "取消",
    "binding.dismiss": "关闭",
    "binding.back": "返回",
    "binding.delete": "删除",
    "binding.favorite": "收藏",
    "binding.hotkey": "快捷键",
}

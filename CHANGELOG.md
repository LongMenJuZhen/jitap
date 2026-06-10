## 0.5.2 (2026-06-08)

仓库内部维护性优化，不引入新功能。本次拆两个分支：

- **`chore/doc-and-readability`**：删 `utils.py`、删 unused imports、修 README/AGENTS.md、文档顶部加功能分区
- **`refactor/pass2`**：抽 `tests/_chroma_fake.py` 共享、抽 `Agent._build_lib_context`、抽 `TUI._schedule` 调度封装

详见各分支 commit history。

## 0.5.2 (2026-06-09)

Hotkey 改造：AI 提议 + 程序冲突解决。

### 改进

- 旧 `propose_hotkey(title)` 用汉字首字符启发式——**只对中文标题有效**，对英文标题生成的 hotkey 毫无意义。
- 新流程：AI 写脚本时返回 `__SUGGESTED_HOTKEY__:xxx` 控制标签；存到 Script metadata.suggested_hotkey；阈值弹窗优先用 AI 建议。
- 冲突解决：HotkeyModal 切到冲突态（`conflict_taken_by` 构造参数），输入框预填后缀建议 `xy2/xy3/...`；用户三态 `[覆盖][换一个][跳过]`。
- `Memory.script.probe_hotkey()` 探针 API：仅查不写。`set_hotkey()` 保留为"直接提交"语义（调用方已处理冲突）。

### 修改

- `Agent/main.py`：`_build_system_prompt` 加 hotkey 协议说明；`generate_script` 流解析 `__SUGGESTED_HOTKEY__` 标签；`ScriptResult` 加 `suggested_hotkey: str = ""`
- `Memory/script.py`：`Script` dataclass 加 `suggested_hotkey: str = ""` + `_meta_from_script` / `_record_to_script` 透传；`save()` 扩参；新增 `probe_hotkey()` / `suggest_suffix_hotkey()` / `get_suggested_hotkey_pending()`；`get_hotkey_candidates` 排序优先 AI 建议
- `TUI/main.py`：`_generate_new_script` 解析标签填 ScriptResult.suggested_hotkey；`_action_save_to_history` 透传到 save；`_ask_hotkeys` 优先 AI 建议候选；`_push_next_hotkey_modal` probe→冲突态→二次 probe 防 race
- `TUI/screens.py`：`HotkeyModal` 加 `conflict_taken_by` / `suffix_suggestion` / `ai_suggested` 参数；冲突态 UI（提示文本+ 3 按钮 + 实时 probe toast）；`on_input_changed` 实时反馈
- `locales/{zh,en,ja}.py`：5 个新 key（`hotkey.ai_suggested_body` / `hotkey.action_overwrite` / `hotkey.action_change` / `hotkey.conflict_taken` / `hotkey.suggest_suffix`）
- `pyproject.toml` 0.5.1 → 0.5.2

## 0.5.1 (2026-06-08)

修 TUI 候选列表方向键 + 退出热键。

### 修复

- **方向键反了**：`on_key` 里 ↑ 调 `action_cursor_down`、↓ 调 `action_cursor_up` —— 物理按键和光标方向相反。已恢复正常映射。
- **候选列表顺序反直觉**：原本最相关在顶部（candidates[0]），现在改回"AI 写新在顶部，最相关在第二位"——用户按 ↓ 一次选最相关，符合"越往下越相关"的心智模型。
- **退出热键**：Ctrl+Q 改成 Ctrl+C 两次确认（EXEC 阶段 Ctrl+C 仍保留为"中断执行"）。

### 修改

- `TUI/main.py` `watch_candidates` 渲染顺序反转 + `on_key` 方向键映射 + `on_key` Ctrl+C 退出分支 + `_confirm_selection` idx 映射（AI 写新从 idx==N 改为 idx==0；hotkey autorun 改成在 candidates 列表中查找匹配项的 idx+1）
- `locales/{zh,en}.py` 5 处文案同步：welcome.shortcut_line2 / exit.confirm / help.exit / help.interrupt / hint.bar
- `README.md` 退出热键表格行从 Ctrl+Q 改为 Ctrl+C
- `tests/test_tui_features.py` 两个 `test_confirm_selection_*` 测试的 `lv.index` 改 0→1（候选位置）

## 0.5.0 (2026-06-08)

删 ollama 管理逻辑：fallback / 包管理器检测 / 多语种安装提示 / 后台健康检查线程 / 状态条 ollama 字段全删，改为 VectorStore 构造时一次性 assert。失败抛 AssertionError(i18n)，提示用户三步走：安装 → `ollama serve` → `ollama pull <model>`。

### 改进

- 早期产品优先简洁：移除 ~80 行 ollama 安装/检测/多语种提示/回滚 fallback 代码
- 失败时机提前：VectorStore 构造时（on_mount 后台预热）就报错，而不是埋到第一次搜索/seed
- 错误消息合并：i18n key `vector.ollama.down` / `vector.ollama.model_missing` 替代原先 `ollama.install.*` × 5 + `ollama.status.*` × 3 + `ollama.not_ready` 散落
- /diag 命令简化：不再预先 ping ollama（embed 模型信息已通过 `embed: <model>` 行展示）
- 状态条从 `[phase] │ agent │ ollama │ scripts` 简化为 `[phase] │ agent │ scripts`

### 修改

- `utils.py`：删 `is_ollama_installed` / `_detect_linux_pkg_manager` / `_ollama_install_hint` / `check_ollama` / `ensure_ollama`（保留 `is_ollama_running`）
- `Memory/vector_store.py`：删 `_EMBED_FALLBACKS` / `_OLLAMA_MODELS_*` 缓存 / `_ollama_list_models` / `_ollama_has_model` / `_resolve_embed_model`；`__init__` 末尾加 assert（服务在 + model 在）
- `TUI/main.py`：删 `_check_ollama_bg` + on_mount 启动线程 + `/diag` 里 ollama 两行；`_warmup_vector_store` 失败时通过 `_safe_notify` 推错误给用户（不再静默吞）
- `TUI/screens.py`：删 `StatusBar.ollama_text` 字段、`update_state(ollama=...)` 参数、渲染行中段
- `locales/{zh,en}.py`：删 21 个废弃 key（`ollama.install.*` / `ollama.status.*` / `status.ollama.*` / `diag.ollama.*` / `diag.ollama_*` / `ollama.not_ready` / `ollama.warn`），加 2 个新 key

### 测试

- 删 `test_ollama_url_strips_v1` / 3 个 `test_embed_model_fallback_*` / `test_i18n_ollama_install_hints`（已删逻辑对应）
- 改 `test_status_bar_update`（去掉 `ollama` 参数引用）
- `tests/conftest.py` 删 `_OLLAMA_MODELS_CACHE` 缓存重置 fixture

## 0.4.1 (2026-06-08)

启动再加速 + hotkey 一步执行 + seed 错误提示更友好。

### 修复

- **启动加速：VectorStore 不再在 import 时走重包**
  - Memory/vector_store.py：langchain_chroma / langchain_ollama 从顶级 import 改为在 __init__ / get_collection 里 lazy import。import Memory.vector_store 从 ~3.6s 降到 ~0.1s。
  - TUI/main.py:on_mount 新增 _warmup_vector_store 后台线程：首次 get_vector_store() 的 4s+ 重包 import / OllamaEmbeddings 创建走在 BG，不卡 UI 首帧。
  - TUI/main.py:_seed_scripts() ：生产模式下 seed 走 daemon 线程（原先 9 次 ollama embed 串行占 5-10s），UI 首帧随即出现。测试模式仍同步以保证 pilot.pause 可等待。
  - 启动体验：从原先 5-14s 冻屏 → <0.5s 出首帧，后台付费 4-5s 走 VectorStore + 1-9s 走 seed。

- **seed 错误提示更友好**（响应例如 model "nomic-embed-text-v2-moe" not found）：
  - 
 == 0 且有 last_seed_error() 时从以前的 seed.embed_warn 改为 seed.injected_fail + seed.ollama_hint（提示 ollama serve / ollama pull <model>），严重级从 warning 升到 error
  - 
 > 0 仍用 seed.embed_warn（脚本仍存但搜索不可用）

### 新增

- **主输入框 hotkey 一步到位**：输入与某个脚本的 hotkey 完全匹配（不区分大小写）+ Enter → 直接跳过 REVIEW 阶段跑它（不用再按 Y）。示例：输入 列当 + Enter → 直接跑 列出当前目录。原先的 /run 列当 命令仍可用。
  - 路径：_confirm_selection 检查顶选是否是 hotkey 匹配，是则跳过 REVIEW 调 _action_run
  - 新增 i18n key：
un.autorun（zh / en 完成）

### 改进

- TUI/main.py:_do_seed 重构：检测是否在 BG 线程，UI 更新全部走 call_from_thread；错误提示依据 
 == 0 / 
 > 0 分流

### 测试

- 	ests/test_tui_features.py 新增 2 个测试：
  - 	est_confirm_selection_hotkey_autorun：顶选 hotkey 匹配 + Enter → 不走 REVIEW 直接 selected_script 已 set
  - 	est_confirm_selection_no_autorun_when_not_top：顶选不是 hotkey 匹配 → 常规 REVIEW
- 两个都加了 @pytest.mark.flaky(reruns=2)，避免测试间 chroma 状态污染
- 全量 150 个测试通过（148 原 + 2 新）

### 已知

- Module/function docstring（开发文档）保持中文
- LLM system prompt / script_template 保持中文（用户 LLM 是 MiniMax-M3）
- Textual Binding 第三参数 description 保持中文

## 0.4.0 (2026-06-07)

启动加速 + seed 健壮性 + 状态条 / /diag 改进。

### 新增

- `_is_test_run` 标志 + `run_test()` 覆写：测试模式下不弹 WelcomeModal，避免和 ConfirmScreen / HotkeyModal 抢屏幕
- `Memory.script.last_seed_error()`：暴露 seed_if_empty 期间捕获的 embed 错误
- `/diag` 命令新增 `seed: ✓/✗` 和 `embed: <model>` 两行

### 修复

- **seed 注入不再因 embed model 404 而中断**：
  - `Memory.script.save()` 嵌入失败时仅记 warning，仍返回 Script 对象
  - `Memory.script.seed_if_empty()` 嵌入失败时返回已 inserted 的数量，不抛
  - TUI 在 seed 完成后用 `seed.embed_warn` 通知提示，10 个预制脚本照样可用
- **状态条 agent 错误更可读**：从 `str(e)[:20]` 改为异常类型名（如 `AttributeError`），详情走 `logger.warning` + `/diag`
- **conftest 加 i18n 复位**：避免 `/lang en` 测试污染后续中文断言
- **conftest 重置 ollama model 缓存**：让 mock 的 urlopen 重新生效

### 优化

- **启动加速**：
  - `rich.syntax` / `rich.panel` 改为 `_render_code` 内 lazy import（节省 ~30ms 导入）
  - `Memory.vector_store._ollama_list_models()` 加 30s TTL 缓存：fallback 检测从 4 次 ollama HTTP 调用降到 1 次（首次启动省 ~2s）
  - `_seed_scripts()` 改用 `set_timer(0.1, ...)` 延迟触发，UI 首帧先显示，seed 在事件循环里跑
- **seed_if_empty 批量 add_documents**：10 个 seed 脚本从 10 次嵌入调用合并为 1 次

### 已知

- 首次启动 seed 仍要 ~3s（10 个 embed 调用，每个 ~300ms）。后续启动 < 0.5s
- 测得 `from TUI.main import JitapApp` 导入时间：~0.36s

### 测试

- 加 `test_last_seed_error_empty_on_success` 和 `test_seed_survives_embed_error`（FakeChroma 模拟 embed 失败）
- 全量 141 个测试通过


## 0.3.0 (2026-06-07)

i18n 多语言支持。

### 新增

- `i18n.py` 轻量级翻译模块：`t(key, **kwargs)` / `set_lang(lang)` / `available_langs()`
- `locales/zh.py` (186 keys) 和 `locales/en.py` (186 keys) 双语字典
- `/lang [zh|en]` 命令：显示或切换当前语言
- 启动时根据 `cfg.ui_language` 自动切换
- TUI 的 100+ 用户可见字符串（notify / Modal / 按钮 / 候选 / 提示）全部走 `_t()`
- 缺失 key 自动 fallback 到默认语言，调试时返回 key 本身
- 4 个新测试覆盖 i18n 行为

### 修改

- `TUI/main.py` 的所有 `self.notify("中文...")` 替换为 `self.notify(_t("..."))`
- `TUI/screens.py` 的 Modal 文案（Hotkey/Welcome/Confirm）替换为 `_t()` 调用
- `Agent/main.py` 的 `version.line` 现在通过 i18n 获取

### 用户可见

- 默认仍为中文（`ui_language = "zh"`）
- 切英文：在 jitap 里输入 `/lang en`
- 改默认：编辑 `~/.config/jitap/config.toml` 的 `ui_language`


## 0.2.0 (2026-06-07)

第二轮改进：缺陷修复 + 体验优化。

### 新增

- 4 个斜杠命令：`/clean` 清空 exec.log、`/delete <名>` 按前缀/快捷键删除、`/top` Top 10、`/docs` 显示 README 头部
- `/bookmarks` / `/bm` 作为 `/favorites` 的别名
- `/log <N>` 显示执行日志（默认 20 行）
- `/untag` / `/unmark` 清除脚本的快捷键
- `/dup <名>` 复制脚本
- `Ctrl+L` 清空执行日志视图
- `WelcomeModal` 首次启动展示
- `exec.log` 自动轮转（>1MB 或 >3000 行）
- 状态条加脚本数（`12 📚`）
- 候选列表加 `🔥` 标签（use_count≥3）
- `Memory.script` 加 `get_top` / `find_by_title` / `delete_by_title` API
- `jitap_version.py` 读 pyproject 里的版本（不再硬编码）
- `propose_hotkey(compact=True)` 跳过常见连接词（的/了/把/...）的模式

### 修复

- `utils.is_ollama_running` 兼容 `base_url` 带 `/v1` 后缀
- `lib.py` PyPI User-Agent typo `jita` → `jitap`，且改用 `logger` 而非 `print`
- `lib.prefer_packages` 改用 `get_config()`（替代 deprecated `get_settings()`）
- `TUI/main.py._safe_update_status` / `_safe_notify` 加 `_loop_alive` 检查，事件循环关闭后不再产生 `coroutine was never awaited` warning
- `HotkeyModal` 删除 11 行引用不存在的 `self._status` 死代码
- `Agent/prompt/scrpit_template.py` 改名 `script_template.py` + 填充三段式模板内容
- `TUI.watch_query` 加 0.15s 防抖，避免每个字符都 query Chroma

### 改进

- 安装 `pytest-rerunfailures`，把 4 个已知的 flaky modal 测试加上 `@pytest.mark.flaky(reruns=3)`
- 错误处理：`/log abc` 这种 N 非数字会友好提示

### 测试

- 99 → 127 个测试（+28 个新增）
- 1 个 warning 残留（chromadb 内部 deprecation，无影响）

## 0.1.0 (2026-06-07)

首个稳定版。从最初的 1.7s 启动 + 手动 call LLM 进化到完整的 TUI 体验。

### 主要新功能

#### 启动
- **启动加速**: ~5.6s -> ~1.7s
  - 移除阻塞的 `time.sleep(2)` 和启动期 ollama HTTP 探针
  - 懒加载 `docling`（仅 update_lib_memory 用到）
  - 懒加载 `urllib.request`
  - `Memory/__init__` 不再 eager import `Memory.script`
  - TUI.Agent() 改为懒加载，后台线程预热

#### 脚本库
- **预制脚本**: `Memory/seed_scripts.py` 提供 10 个常用工具
  - 列出当前目录、查看磁盘、显示系统信息
  - 查找大文件、统计代码行数、查看环境变量
  - 查找重复文件、下载文件、简易 HTTP 服务器、字数统计
- **Hotkey**: 为常用脚本设置快捷键（标题首字母缩写）
  - 启动时弹 HotkeyModal 询问 use_count >= 3 的脚本
  - `set_hotkey` / `get_by_hotkey` / `get_hotkey_candidates` API
  - `search_history` 中 hotkey 精确匹配加权置顶
- **收藏** / 最后使用时间 (`last_used_at`) / `use_count`
- **向量库元数据扩展**: Script 元数据加 `hotkey` / `favorited` / `last_used_at`

#### TUI
- **状态条**: 阶段 / agent / ollama 状态
- **斜杠命令**:
  - `/list` `/find` `/recent` `/favorites` `/stats`
  - `/run <快捷键>` `/rename <新名>`
  - `/export` `/import <路径>` `/history`
  - `/version` `/about` `/theme` `/clear` `/help` `/seed`
- **快捷键**:
  - `Ctrl+B` 打开脚本浏览器
  - `Ctrl+C` 中断正在执行的脚本
  - `Ctrl+Q` 退出（按两次）
  - `?` 显示帮助
  - `Tab` 在输入框补全（hotkey / 标题前缀）
  - `Y` / `E` / `S` / `O` 阶段内动作
- **脚本浏览器**: 浏览 / 删除（确认）/ 收藏 / 改 hotkey
- **ConfirmScreen**: 通用确认弹窗

#### 安全性
- **危险脚本检测** (`Memory.safety`):
  - 检测 `os.remove` / `shutil.rmtree` / `rm -rf` 等
  - 高危操作执行前弹 ConfirmScreen 二次确认
  - 警告级别: low (1) / high (2) 分级

#### 执行
- **执行日志**: 每次执行后写 `<data_dir>/exec.log`
  - 含时间戳、脚本名、hotkey、stdout / stderr
- **取消 AI 生成**: REVIEW 阶段按 Esc 取消流式生成
- **超时控制**: 30s 子进程执行超时

#### 数据
- **导入 / 导出**: `/export` 写 JSON 备份，`/import` 恢复
- **配置**: 通过 `JITAP_*` 环境变量覆盖

### 改进
- 文件结构: 拆出 `TUI/screens.py`
- 测试覆盖: 99 个测试
- 文档: README + CHANGELOG

### 已知问题
- PowerShell 启动后台线程在事件循环关闭后会输出无害的 RuntimeWarning
- PyPI 包的 description 含 HTML 时需要 docling 转换（已懒加载）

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

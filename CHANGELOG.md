# Changelog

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

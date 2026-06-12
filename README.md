# jitap

> Python 友好的 AI 脚本库 TUI — 让 LLM 写一次性脚本，下次直接搜出来跑。

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)
[![Python 3.14+](https://img.shields.io/badge/python-3.14+-blue.svg)](https://www.python.org/)

## 介绍

这是一个追求响应速度的agent。你是否厌倦了那些完成任务需要一两个小时，哪怕只是一个翻译文章也需要十几分钟的所谓的长期Agent?
不同于他们,这个项目希望可以对简单的任务实现几乎实时的响应。(虽然选择了python这么一个不太快的语言🤣)
为此，我们的思路是让AI生成一个可以执行的脚本在通过脚本来完成任务，而不是AI通过MCP或者CLI来一步一步执行。这里没有常见Agent的loop。有的只是一个个python脚本和搜索匹配。
一个典型的流程：

```
第一天早上，用户提出了一个需求，
程序检查的脚本库，发现没有任何脚本匹配，于是调用AI当场写脚本。
第二天，当用户提出相似的需求时，程需匹配脚本直接执行。
在空闲时程序请求传统的Agent对脚本们进行去重优化。
另一方面，当同一个脚本被使用了足够多时，程序应该向用户推荐设置一些快捷键。
```

### 特性

- 🚀 **启动飞快** — 懒加载 agent、预热后台线程，TUI 0.6s 出现
- 🧠 **RAG 检索** — 把你常用的 PyPI 包文档喂给 LLM，生成更准
- 📚 **脚本历史** — 所有用过的脚本都存到本地向量库（ChromaDB）
- ⭐ **收藏 / 快捷键** — 用多了自动弹建议，自己也可手动 `Ctrl+B` 管理
- 🌱 **预制脚本** — 首次启动注入 10 个常用工具（列目录、磁盘、系统信息、查大文件、行数统计、环境变量）
- ⚠️ **危险检测** — 执行前扫描 `rm -rf` / `shutil.rmtree` 等模式，高危操作要二次确认
- 🛠 **斜杠命令** — `/list` `/find` `/recent` `/stats` `/run <快捷键>` 等
- 🪟 **可中断** — `Ctrl+C` 中断正在执行的脚本，`Esc` 取消 AI 生成
- 👋 **欢迎提示** — 首次启动展示键位速查
- 📜 **执行日志** — 每次执行落 `<data_dir>/exec.log`，自动轮转（>1MB）

### 如何使用

### 安装

需要 Python 3.14+ 和 [uv](https://github.com/astral-sh/uv)。

```bash
git clone https://github.com/LongMenJuZhen/jitap.git
cd jitap
uv tool install -e .     # 安装 jita 命令到 uv tool 目录
```

或者 dev 模式（自己改 src/）：

```bash
uv sync
uv run jita
```

### 配置

首次启动会复制一份默认配置到：

- Linux: `~/.config/jitap/config.toml`
- macOS: `~/Library/Application Support/jitap/config.toml`
- Windows: `%APPDATA%\jitap\jitap\config.toml`

最少要设置 `[llm].api_key`，其他可保持默认。

#### 用 Ollama（推荐本地）

```toml
[default.llm]
api_key = "ollama"  # 任意非空字符串
base_url = "http://localhost:11434/v1"
model = "qwen2.5-coder:7b"
```

### 运行

任意目录敲 `jita` 启动 TUI：

```bash
jita
```

dev 模式带热重载：

```bash
uv run textual run --dev src/jitap/TUI/main.py:JitapApp
```

### 使用

1. 在输入框用中文描述要做的事（"把当前目录所有 png 缩到 800px"）
2. ↑↓ 选候选，回车确认
3. 看到生成的代码，按 `Y` 执行 / `E` 编辑 / `S` 保存到历史
4. 多次用过的脚本会被建议一个快捷键

#### 快捷键

| 键        | 阶段            | 作用                 |
| -------- | ------------- | ------------------ |
| `Enter`  | INPUT         | 确认选择 / 直接执行        |
| `↑ / ↓`  | INPUT         | 选候选                |
| `Esc`    | INPUT         | 清空                 |
| `Y`      | REVIEW        | 执行                 |
| `E`      | REVIEW        | 在编辑器中打开            |
| `S`      | REVIEW        | 保存为新脚本到历史          |
| `O`      | EXEC          | 展开/折叠代码            |
| `Ctrl+C` | EXEC          | 中断正在执行的脚本          |
| `Esc`    | REVIEW / EXEC | 返回输入（AI 生成时会取消）    |
| `Ctrl+B` | 任何            | 打开脚本浏览器            |
| `Ctrl+C` | 任何            | 退出（按两次，EXEC 阶段是中断） |
| `Ctrl+L` | 任何            | 清空执行日志视图           |
| `?`      | INPUT         | 帮助（含已设快捷键的脚本）      |

#### 斜杠命令

| 命令             | 作用                                |
| -------------- | --------------------------------- |
| `/list`        | 打开脚本浏览器（= Ctrl+B）                 |
| `/find <词>`    | 在标题/描述中搜索（`-c` 搜代码）               |
| `/recent`      | 最近用过的 10 个                        |
| `/favorites`   | 收藏的脚本（`/bookmarks` 同义）            |
| `/top`         | 最常用 Top 10                        |
| `/stats`       | 统计信息                              |
| `/run <快捷键>`   | 按快捷键直接执行                          |
| `/delete <名>`  | 按标题前缀或快捷键删除（要确认）                  |
| `/untag <名>`   | 清除脚本的快捷键                          |
| `/rename <新名>` | 重命名当前选中的脚本                        |
| `/clean`       | 清空 `exec.log`（要确认）                |
| `/log [N]`     | 最近 N 条执行日志（默认 20）                 |
| `/docs`        | 显示 README 头部                      |
| `/diag`        | 健康检查（ollama / 数据目录 / agent / 脚本库） |
| `/version`     | 显示版本                              |
| `/theme`       | 切换亮/暗                             |
| `/clear`       | 清空输入框                             |
| `/help`        | 斜杠命令帮助                            |

#### 脚本浏览器

`Ctrl+B` 打开，支持：

- `↑↓` 选

- `Enter` 选来用

- `D` 删除（要确认）

- `F` 切换收藏

- `H` 改快捷键（可清除）
  
## 开发

### todo
- rewrite in ~~english~~ rust
- 用一个真实的场景测试
- 长期agent
- 用更成熟的I18n方案。
### 决策
  
#### 关于一系列本地模型的考虑
  
  在设计的开始，我们其实考虑过很多通过神经网络来优化用户体验的方法，包括但不限于：

- 支持语音转文字的输入
  当我们越来越意识到，在python中实现这些会极大的拖慢程序的速度。
  在早期应该先证明jita这种思路是可行的，而不是在意这些锦上添花的东西。
  所以对于需要模型参与才能实现的功能需要慎重。
  
#### 既然要追求速度，为什么还要用python？
  
  虽然跑得慢，但是他生态成熟，语法简单，开发速度快。对于早期实验各种交互体验会非常方便。
  当软件成熟到一定程度，各个流程的细节被确定，各种功能达到一种稳定之后，我们会考虑用rust重写一遍,以获得更好的性能。在这个AI的时代，这并不是不可能。
  
#### 还有哪些功能也暂时被搁置？
  
  安全，我们真的没有时间去搞这个沙箱了，说到底，整个开源社区所有Agent的就没几个有沙箱的。

#### 关于依赖管理

保证 ollama 可用是用户/包管理器的事，程序不内置太多逻辑去处理这件事。
0.5.0 起，jitap 在首次构造 `VectorStore` 时一次性 assert ollama 服务在跑 + embed model 已 pull；不可用就抛清晰错误，让用户自己解决（安装 / `ollama serve` / `ollama pull <model>`）。

#### I18n 应该独立存在吗？
应该，TUI,报错，脚本描述，甚至未来的skill和GUI都会用到翻译功能。i18n是不同于TUI的独立模块。

#### 数据存储

| 内容   | 位置                             |
| ---- | ------------------------------ |
| 脚本历史 | `~/.local/share/jitap/`（或平台对应） |
| 向量库  | 同上 `lib/`                      |
| 配置   | `~/.config/jitap/config.toml`  |
| 执行日志 | `<data_dir>/exec.log`          |

数据目录由 `platformdirs` 决定（Linux `XDG_DATA_HOME`、macOS `~/Library/Application Support/`、Windows `%LOCALAPPDATA%`）。想换路径请用 platformdirs 的标准环境变量（`XDG_DATA_HOME` / `APPDATA`），jitap 不发明自己的覆盖。
#### 输入交互逻辑
- 首先检测是不是/开头。是的话候选栏应该提示前缀匹配的命令
  - 按一次上箭头或者tab,焦点聚焦到候选项最下面的选项,候选项应该是全部前缀匹配的命令和对命令简短的解释，排序随意，不用去考虑记录哪个命令用了几次的状态信息
  - 选中候选命令后按回车或tab执行命令
- 如果不是/开头，视为对脚本自然语言的描述，利用memory/script提供的查询逻辑提供候选项
  - 在输入时，按一次上箭头或者tab，焦点聚焦到候选项最下面的选项，候选项应该是越靠空间下面的推荐度越高。越空间上面的推荐度越低。
  - 进入候选项时，通过上下箭头再空间上导航（上箭头意味着空间上上一个选项，推荐度上更弱的一个。下箭头意味着空间上下一个选项，推荐度上更强的一个。）
  - 匹配脚本时，候选项的空间最上方的选项始终是：叫AI写个新的。如果选中这个选项按回车，就直接请求ai写脚本
    - 选中其他候选项时，按tab复用就脚本执行。
  - 历史脚本是tab是进入review，回车是直接执行。生成新脚本的情况tab和回车都是一样的结果：请求agent,写完之后进入review。
- 如果不选择候选项再输入框直接回车，请右下角弹出通知提示"按上箭头或者tab"
### 测试

```bash
uv run pytest                    # 全部
uv run pytest tests/test_X.py    # 单文件
uv run pytest -k pattern         # 按名字过滤
```

### 多语言

`jitap` 启动时会读 `cfg.ui_language`，决定界面语言：

- `zh`（默认）：中文
- `en`：英文

运行时切换：在 jitap 里输入 `/lang en`（或 `/lang zh`）。修改默认值：编辑
`config.toml` 里的 `ui_language` 字段，或设环境变量 `JITAP_UI_LANGUAGE=en`。

locale 文件在 `locales/<lang>.py`，加新语言直接 `locales/ja.py` 然后
`MESSAGES = { ... }` 即可。详见 [i18n.py](i18n.py)。

## 0.2.0 变更

详见 [CHANGELOG.md](CHANGELOG.md)。

### 缺陷反馈

明显的功能缺失或报错请直接提 issue。如果你 fork 后自己改了核心 prompt，
`Agent/prompt/script_template.py` 是 AI 写脚本时的参考模板。

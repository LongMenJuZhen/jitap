# JITA:Just in time agent

<img title="" src="file:///D:/codes/jitap/doc/jita-icon.png" alt="jita-icon.png" width="107" data-align="center">

## 首先我想说：

Agent 太慢了，给我快一点！

## feature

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

## scenario

<img title="" src="file:///D:/codes/jitap/doc/senario.png" alt="senario.png" width="276" data-align="center">

## 架构：

### 运行时依赖

| 包           | 版本下限     | 作用                                             |
| ----------- | -------- | ---------------------------------------------- |
| `anthropic` | ≥0.105.2 | LLM 客户端(兼容 Anthropic Messages API,Ollama 也走这个) |
| `chroma`    | ≥0.2.0   | ChromaDB(可能被 langchain-chroma 间接拉入)            |
| `dynaconf`  | ≥3.2.13  | 配置文件加载(包内默认 + 用户覆盖)                            |
| `langchain` | ≥1.3.2   | LangChain 核心                                   |
| `rich`      | ≥15.0.0  | 终端富文本渲染                                        |
| `textual`   | ≥8.2.7   | TUI 框架                                         |

### 开发依赖 (dependency-groups.dev)

| 包        | 版本下限   | 作用   |
| -------- | ------ | ---- |
| `pytest` | ≥9.0.3 | 测试框架 |

### 隐含但不在 `pyproject.toml` 的系统依赖

- **Ollama 服务**
- **Python 3.14+**

## 展望：

- [ ] 用rust重写,获取性能优化

- [ ] 沙盒机制

- [ ] 自己实现归纳脚本的agent

- [ ] 本地模型支持

- [ ] GUI

## 链接：

- Github:[LongMenJuZhen/jita: Agent that works just in time](https://github.com/LongMenJuZhen/jita)

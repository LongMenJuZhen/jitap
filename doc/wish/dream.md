# dream 反刍

把脚本库里"用得久但没人管"的部分拉出来，让 agent 离线分析、整理、回写。
目标是让脚本库**自我收拢**：相似脚本合并、报错的脚本加 try/except 健壮性、删掉被遗忘的废稿。

## 命令拆分

3 个独立子命令，关注点分离：

```powershell
# 1. Dry-run：把脚本 dump 到文件夹 + 写 AGENTS.md + 记 snapshot
jita dream -f ~/dream_2026-06-11/

# 2. Agent：在文件夹里跑 agent（agent 自己读 AGENTS.md）
jita dream-agent -f ~/dream_2026-06-11/ -a claude-opus

# 3. Apply：把 agent 的建议写回 Chroma（先 diff 再确认）
jita dream-apply -f ~/dream_2026-06-11/
```

也可以走 ACP（[Agent Client Protocol](https://agentclientprotocol.com/get-started/introduction)）让外部 agent 直接读 dream 文件夹。

## 输出目录结构

```
dream_2026-06-11/
├── AGENTS.md                 # 提示词 + 启动时刻 + 脚本统计
├── snapshot.json             # 启动时的 script_id 列表（apply 时 diff 用）
├── pdf_extract.py            # dump 出来的现有脚本（PEP 723 metadata 在头部）
├── image_resize.py
├── ...                       # 全部现有脚本
├── _proposed/                # agent 的新产出
│   ├── pdf_table_extract.py  # 基于 pdf_extract + pdf_split 合并
│   └── image_watermark.py    # 加新功能
└── _report.md                # 人类可读的变更说明：合并了什么、改了什么、为什么删
```

每个 `.py` 文件头部 PEP 723 inline metadata 形式存元数据（自造 key）：

```python
# /// script
# requires-python = ">=3.12"
# jitap-title = "PDF 提取文字"
# jitap-hotkey = "pdf2t"
# jitap-use-count = 17
# jitap-last-used = "2026-06-08T14:22:01"
# jitap-favorited = false
# ///
import pypdf
...
```

## dream 干什么

**默认保守**。dream agent 只做：

1. **合并相似脚本**：当 2+ 个脚本做的事高度重合时，合并成 1 个，参数化差异
2. **加 try/except 健壮性**：对 `last_used_at` 之后多次报错的脚本（`exec.log` 里有 Traceback），包 try/except
3. **删废稿**：`use_count == 0` 且 `last_used_at` 为空 且 `created_at` 超过 30 天的脚本，可考虑删除

**不做**：

- **不加新功能**。新脚本（`use_count` 低、`last_used_at` 为空）原样保留，不被加复杂逻辑。理由是 use_count 低意味着用户还没验证它，加功能容易翻车；等用户跑过几次、有了反馈再考虑。
- 不改业务逻辑主体（"PDF 转 txt"还是转 txt，不变成"PDF 通用处理"）
- 不动 hotkey（用户设的快捷键是承诺，dream 不擅自改）

## 不需要锁文件

dream 跟 TUI 互不打扰：

- dream 写**自己的文件夹**（-f 指定），TUI 不碰这个目录
- dream dry-run 阶段**只读 Chroma**（启动时 snapshot 一份到内存/临时文件）
- TUI 正常 add/edit/delete 脚本 → 写 Chroma，dream 不写

所以锁文件设计**完全不需要**。`jita dream` 跟 `jita` TUI 可以同时跑。

唯一需要小心的是 `--apply` 那一刻（很短，秒级）。见下面。

## apply 的 diff + skip 流程

`jita dream-apply` 不是无脑写回。完整流程：

```
$ jita dream-apply -f ~/dream_2026-06-11/

读取 ~/dream_2026-06-11/snapshot.json
  → 启动时是 50 个脚本

重新调 get_all() 拿当前 Chroma 状态
  → 现在是 53 个脚本

diff 结果：
  + 新增 3 个（dream 期间）：
      "RSS 解析 v2" (sid=abc)
      "新爬虫"     (sid=def)
      "测试脚本"   (sid=ghi)
  - 删除 0 个
  ~ 改动 0 个

agent 建议的变更（dry-run 期间产出）：
  [create]  pdf_table_extract.py   基于 pdf_extract, pdf_split
  [update]  image_resize.py        加 hotkey 提示
  [delete]  old_helper.py          重复于 image_resize

⚠️  跳过 3 个新脚本（dream 没看见，要不要也对它们 dream？）
   [2] 否 — 跳过（默认）
   [1] 是 — 重新跑 dream（用 -f ~/dream_2026-06-11_v2/）

确认 apply 上述 3 个变更？[y/N]
```

### skip 列表的判断

- **新增**：snapshot.json 里没有、`get_all()` 里有
- **删除**：snapshot.json 里有、`get_all()` 里没有
- **改动**：snapshot.json 和 `get_all()` 都有，但 `last_used_at` / `use_count` / `code` 任意一个变了

被改动的脚本在 apply 阶段**也跳过**（因为 dream 不知道它现在长什么样）。但用户可以选择**强制 apply update**——这种情况下，agent 输出的 update 是基于原版，apply 时要二次确认 diff。

### skip 列表的默认值

**默认跳过** dream 期间出现的新/改/删脚本。理由是新脚本 `use_count` 低、没积累数据，dream agent 看了也不会动它（按"积累使用数据再 dream"的原则）；用户**显式 opt-in**（输入 [1]）才重新跑 dream。

如果用户直接 y/N apply 走完没选 [1]，这 3 个新脚本就**只是被报告了"我没看见"**，不参与本次 apply。

### apply 的实际写入

agent 的产出有两部分——文件 + 结构化元数据：

**A. 文件**（人 review 用，放 `<dream-dir>/_proposed/`）：
- 创建的脚本：完整 `.py` 文件（含 PEP 723 metadata）
- 更新的脚本：`_proposed/<原文件名>.py.new`（完整新版本）
- 删除的脚本：不放文件，在 `_report.md` 里说明

**B. 元数据**（apply 阶段读，权威数据源，放 `<dream-dir>/_changes.json`）：

```json
{
  "version": 1,
  "generated_at": "2026-06-11T18:30:00",
  "changes": [
    {
      "file": "pdf_table_extract.py",
      "action": "create",
      "title": "PDF 表格提取",
      "suggested_hotkey": "pdf2tbl",
      "code_file": "_proposed/pdf_table_extract.py",
      "based_on": ["<pdf_extract.sid>", "<pdf_split.sid>"]
    },
    {
      "file": "image_resize.py",
      "action": "update",
      "title": "图片缩放",
      "suggested_hotkey": "",
      "code_file": "_proposed/image_resize.py.new",
      "based_on": ["<image_resize.sid>"]
    },
    {
      "file": "old_helper.py",
      "action": "delete",
      "title": "old_helper",
      "suggested_hotkey": "",
      "code_file": "",
      "based_on": ["<old_helper.sid>"]
    }
  ]
}
```

**为什么分文件 + 元数据**：
- `code` 字段塞进 JSON 会让 `_changes.json` 膨胀（100KB+），用 `code_file` 指针指向 `_proposed/` 里的文件更干净
- apply 阶段读 `_changes.json` 拿权威数据（`action` / `based_on`），`_proposed/` 里的文件只是给人 review 用
- `based_on` 必填（即使是 `delete` 也要填被删脚本的 sid），apply 阶段用 `based_on` 做合并血缘追踪

apply 时：
- `create` → 调 `Memory.script.save()`，新建脚本
- `update` → 调 `_patch_metadata({code, title, suggested_hotkey})`
- `delete` → 调 `remove()`

`based_on` 字段可以拿来**自动 +1 use_count** 到原脚本上（被合并/删除的脚本相当于"被消耗了"），但这条待定，明天确认。

## agent 提示词要点

`AGENTS.md` 写给 dream agent 看的，至少要包括：

- 项目一句话背景
- 文件结构约定（每个 .py 是 jitap 里的一个脚本，PEP 723 metadata 字段含义）
- dream 的具体目标（**只合并 + 加 try/except 健壮性，不加新功能**）
- 新脚本慎重（use_count 低的脚本不改）
- 输出约定：`_proposed/` 放新文件，`_report.md` 写变更说明
- 用 tool_use 提交（schema 同 `submit_script`，加 `file` / `action` / `based_on` 字段）

具体内容明天起草。

## 暂时不动手

- 这个文档记录的是**设计决议**，不是开工清单
- 实现放明天（dream 命令 + PEP 723 dump + diff/skip apply 流程）
- 一次性 commit，不在 TUI 重构 PR 里混

## 决议记录

- 2026-06-11 用户拍板：
  - dream = 离线分析（dump）+ apply = 写回，二段式避开绝大多数 data race
  - dream 默认保守：只合并 + 加 try/except 健壮性，不加新功能
  - 新脚本不过滤，提示词约束 agent 行为
  - apply 必先 diff + skip + 二次确认
  - 元数据落 PEP 723 inline metadata

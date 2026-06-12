# jitap 脚本生成模板

AI 在生成 jitap 脚本时的参考结构。所有 jitap 生成的脚本都应遵循：

## 三段式结构

### 1. 读取输入（input）
从 `sys.argv` / `input()` / `os.environ` 读取用户参数。
对参数做基本校验，给出友好的错误提示（不要只 print stacktrace）。

### 2. 执行核心逻辑（transform）
把输入处理成目标输出。这一段应该有清晰的小函数，
每个小函数职责单一。出错时 raise 具体的异常类型。

### 3. 输出结果（output）
- 把结果 print 到 stdout（jitap 会捕获并显示）
- 复杂的结构用 `json.dumps(..., ensure_ascii=False, indent=2)` 序列化
- 错误也走 print（exit code 反映在 jitap UI 上）

## 强制要求

- 脚本**必须**有 `if __name__ == "__main__":` 入口
- 顶部 1-3 行注释写明脚本用途（jitap 会用作 title）
- 依赖用 `# requirements: package1, package2` 注释
- 不要做任何网络请求、文件写操作（除非用户明确要求）
- 不要 require 任何非标准库的 GUI / 浏览器自动化

## 好脚本示例骨架

```python
"""<一句话说明这个脚本做什么>"""
# requirements: requests

import sys
import requests


def fetch(url: str) -> dict:
    """抓取并解析 JSON。"""
    resp = requests.get(url, timeout=10)
    resp.raise_for_status()
    return resp.json()


def main() -> int:
    if len(sys.argv) < 2:
        print("用法: python script.py <url>")
        return 1
    try:
        data = fetch(sys.argv[1])
        print(f"标题: {data.get('title')}")
        print(f"字段: {len(data)} 个")
    except Exception as e:
        print(f"错误: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

## 反面教材

- 没有任何函数，全在 if __name__ 块里写 200 行（不可测）
- 静默吞异常：`try: ... except: pass`
- 把整个 stdout 灌进 `print()`（jinja 模板字符串几千行）
- 用 `os.system("rm -rf /")`（jitap 会拦，标为高危）

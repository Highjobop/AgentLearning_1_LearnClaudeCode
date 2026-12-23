# 1. Agent 是什么

Agent = 模型(LLM) + 泛化的操作环境(Harness)

## s01: Agent Loop

*"One loop & Bash is all you need"* — 一个工具 + 一个循环 = 一个 Agent。

**Harness 层**: 循环 — 模型与真实世界的第一道连接。

一个 while True 循环，模型调用工具就继续，不调用就停。整个过程只有两个信号：`stop_reason` 是否等于 `tool_use`

> 第 1 步放消息 → 2 发模型 → 3 追加回答判信号 → 4 执行工具收结果 → 5 结果喂回

![Agent Loop](E:\我很热爱学习 少玩游戏\agent\learn-claude-code\s01_agent_loop\images\agent-loop.svg)

### 用读文件走一遍循环

`messages` 是对话历史。每次调用 `client.messages.create(...)` 都把更新后的历史发给模型。假设 `hello.txt` 里写着 `Hello`，这次对话会依次追加四条消息。

| role | 消息内容 |
|---|---|
| `user` | 帮我读一下 hello.txt |
| `assistant` | 请求调用 `bash`，命令是 `cat hello.txt` |
| `user` | Python 把工具结果 `Hello` 发回模型 |
| `assistant` | 文件内容是 Hello。 |

第三条也用 `user`，因为程序代表**调用方**回传结果。模型提出请求，Python 负责执行。

### 为什么要判断两次 `tool_use`？

```python
messages.append({"role": "assistant", "content": response.content})
if response.stop_reason != "tool_use":  # 看整次回复，决定是否退出循环
    return

results = []
for block in response.content:          # 一次回复可以包含文字和多个工具请求
    if block.type == "tool_use":       # 看当前内容块，决定是否执行
        output = run_bash(block.input["command"])
        results.append({"type": "tool_result", "tool_use_id": block.id, "content": output})

messages.append({"role": "user", "content": results})
```

- 先保存模型回复再判断退出，这样最后一次回答也留在 `messages` 里。
- `block.input` 是字典。上例中取出 `"command"` 对应的值，就得到 `"cat hello.txt"`。
- `tool_use_id` 填原请求的 `block.id`。一次读两个文件时，模型就能分清每个结果对应哪次请求。

## s02: Tool Use

新增工具：写函数 → 在 `TOOLS` 声明参数 → 在 `TOOL_HANDLERS` 注册函数。主循环按工具名查表。

### 文件读写

```python
# int | None 是可接受的类型，= None 是默认值，-> str 是返回类型
def run_read(path: str, limit: int | None = None) -> str:
    with open(path, "r", encoding="utf-8") as f:  # f 是文件对象，退出 with 自动关闭
        if limit is None:
            return f.read()  # 读全文。read(2) 只读两个字符
        lines = f.readlines()  # 读成列表，每行保留原来的换行符
        return "".join(lines[:limit])  # 先取前几行，再拼成字符串

def run_write(path: str, content: str) -> str:
    with open(path, "w", encoding="utf-8") as f:  # w 覆盖，a 追加
        f.write(content)
    return f"成功写入 {path}"  # f 紧挨引号，{} 中的表达式会被求值
```

教材用 `read_text().splitlines()` 去掉行尾换行符，所以用 `"\n".join(lines)` 恢复行间换行。

### 工具分发与 `**` 解包

`TOOLS` 告诉模型能用哪些工具。`properties` 描述参数，`required` 列出必填项。`read_file` 只要求 `path`，省略 `limit` 时使用默认值。

```python
TOOL_HANDLERS = {
    "read_file": run_read,    # 存函数对象，不加括号
    "write_file": run_write,  # 字典和列表的最后一项可保留逗号
}

# 假设 block.name 是 "read_file"，block.input 是 {"path": "hello.txt", "limit": 2}
handler = TOOL_HANDLERS[block.name]  # 取出 run_read
output = handler(**block.input)      # 等价于 run_read(path="hello.txt", limit=2)
```

`**` 将字典展开成关键字参数，键是参数名，值是实参。工具名不存在时，`TOOL_HANDLERS[name]` 报 `KeyError`，`TOOL_HANDLERS.get(name)` 返回 `None`。

## s03: Permission

模型提出工具请求，`agent_loop` 在执行前调用 `check_permission(block)`。

```text
check_permission(block)
  ├─ check_deny_list() ─ 命中禁止项 → False（如读取 .env）
  │  ↓ None，继续检查
  ├─ check_rules() ───── None → True（如读取 note.md）
  │  ↓ 需要审批（如写入 note.md）
  └─ ask_user() ─┬─ "allow" → True
                 └─ "deny"  → False
```

拒绝时仍用 `block.id` 回传 `tool_result`，再用 `continue` 跳过当前工具，同一轮的其他请求照常处理。

### `args` 从哪里来？

`check_rules(block.name, block.input)` 按位置传参。模型提供工具名和参数值，`tool_name`、`args` 是我们起的形参名。

```python
tool_name = "write_file"                           # block.name
args = {"path": "my_code/note.md", "content": "学习 S03"}  # block.input
args["path"]             # "my_code/note.md"，缺少必填键会报 KeyError
read_args = {"path": "hello.txt"}
read_args.get("limit", 5)  # 5，缺少键时返回默认值，不修改字典
```

权限检查把 `args` 整体传进去，执行工具时才用 `handler(**args)` 拆成 `path`、`content` 两个关键字参数。

### 用 `Path(...).name` 取文件名

`Path(...)` 把路径字符串转成路径对象。`.name` 取路径的最后一部分，返回字符串，保留扩展名。它是属性，后面不加括号。

```python
from pathlib import Path

Path("my_code/note.md").name      # "note.md"
Path("config/.ENV").name.lower()  # ".env"，取出文件名后转小写

# .env 常存放 API 密钥，读写都要拦截。遍历列表每次取一个元素，遍历字符串每次取一个字符。
".env" in ".env.example"    # True，字符串查子串
".env.example" in [".env"]  # False，列表按完整元素匹配
```

### 用 `lambda` 把判断条件存进字典

`lambda 参数: 表达式` 创建一个匿名函数。调用时计算冒号右边的表达式，自动返回结果。

```python
rule = {
    "tools": ["write_file"],
    "check": lambda args: Path(args["path"]).name == "note.md",
}

check = rule["check"]  # 取出函数，此时还没判断
check(args)            # True，等价于 rule["check"](args)

# and 左边为假就跳过右边。若 Bash 只提供 command，就不会误取 args["path"]
need_ask = tool_name in rule["tools"] and check(args)  # True，需询问用户
```

### 审批输入和返回值

```python
choice = "  YeS ".strip().lower()  # 模拟 input()，去掉首尾空白 → "YeS" → "yes"
decision = "allow" if choice in ["y", "yes"] else "deny"  # 直接回车也拒绝
bool("deny")          # True！非空字符串都为真
decision == "allow"   # 比较具体内容，得到布尔值
# choice in ["y", "yes"] 等价于 choice == "y" or choice == "yes"（左边为真就跳过右边）
```

- `-> str | None` 标注返回原因字符串或 `None`。用 `reason is not None` 判断是否命中。遍历规则时，命中就 `return`，全部检查完才能返回 `None`，否则会漏掉后面的规则。
- `-> bool` 标注预期返回 `True` 或 `False`。类型标注不会自动转换返回值。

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

### 工具分发与 `**` 解包

`TOOLS` 告诉模型能用哪些工具。`properties` 描述参数，`required` 列出必填项。比如 `read_file` 只要求 `path`，省略 `limit` 时用函数的默认值。

```python
# 假设 block.name 是 "read_file"，block.input 是 {"path": "hello.txt", "limit": 2}
handler = TOOL_HANDLES[block.name]  # 查到函数 run_read，这一步还没调用
output = handler(**block.input)     # 等价于 run_read(path="hello.txt", limit=2)
```

`**` 把字典展开成关键字参数，键是参数名，值是传入的实参。用 `handlers.get(name)` 查不到时返回 `None`，用 `handlers[name]` 会报 `KeyError`。

### 读全文还是取前几行？

```python
def run_read(path: str, limit: int | None = None) -> str:
    with open(path, "r", encoding="utf-8") as f:
        if limit is None:
            return f.read()                      # 全文字符串
        return "".join(f.readlines()[:limit])   # 取前几行，拼成字符串
```

- `int | None` 表示整数或 `None`，`= None` 设置默认值，`-> str` 标注返回类型。
- 文本模式下，`f.read(2)` 读两个字符，`f.readlines()[:2]` 先读完再取前两行。
- `readlines()` 保留行尾换行符，所以用 `"".join(lines)`。教材用 `read_text().splitlines()` 去掉了换行符，再用 `"\n".join(lines)` 补回行间换行。

### 练习里容易忘的写法

- `with open(...) as f` 中的 `f` 是文件对象，退出代码块时自动关闭。`"r"` 读，`"w"` 覆盖写，`"a"` 追加写。
- `f"成功写入 {path}"` 把变量值放进字符串，前缀 `f` 紧挨引号。
- Python 字典和列表中，相邻项之间必须加逗号，最后一项后面的逗号可省略。
- `messages.append(...)` 追加一条消息。模型返回的 `response.content` 用 `assistant`，程序回传的工具结果 `results` 用 `user`。

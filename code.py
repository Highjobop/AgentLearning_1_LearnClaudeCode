from pathlib import Path


# MODEL = 
# SYSTEM =   #系统指令（比如 你是一个编程助手）

# ———————— S02 ————————
TOOLS = [
    {
        "name": "read_file",
        "description": "Read file contents",
        "input_schema":  # 工具调用的输入参数的格式定义
        {
            "type": "object",  #类比python的字典
            "properties":  # 这里面的参数名称要和下面函数的形参名称对应
            {
                "path": {"type": "string"},
                "limit": {"type": "integer"},
            },
            "required": ["path"],   # 必须提供的参数。这里没要求必须提供limit。这里随便加不加逗号
        },  #这里随便加不加逗号（建议统一保留）
    },
    {
        "name": "write_file",
        "description": "Write file contents",
        "input_schema":
        {
            "type": "object",
            "properties":
            {
                "path":{"type":"string"},
                "content":{"type":"string"},
            },
            "required":["path","content"]
        }
    },
]


# 读取文件 tool
# path 路径； limit 最多返回多少行
# int | None 类型可以是整数或者None；= None 默认值为None
def run_read(path:str, limit: int | None = None):     
    with open(path, "r", encoding="utf-8") as f:   # "w"写入write，"r"读取read，"a"append追加
        if limit is None:
            return f.read()  # 读整个文件        
        lines = f.readlines()  # 逐行读        
        return "".join(lines[:limit])  # 合并拼接成字符串

# 写文件 tool
def run_write(path:str, content:str):
    with open(path, "w", encoding="utf-8") as f:   # "w"写入write，"r"读取read，"a"append追加
        f.write(content)
    return f"Write successfully: {path}"   # 格式化字符串 f""，f后面不能有空格

TOOL_HANDLERS = {
    "read_file": run_read,
    "write_file": run_write,
}

# ———————— S03 ————————
# 禁止执行 列表
DENY_COMMANDS = [
    "rm -rf /",  # remove，尝试递归强制删除根目录下的内容
    "sudo",  # superuser do，获取管理员权限
    "shutdown",  # 关闭系统（≈关机）
    "reboot",  # 重启系统，（≈重启电脑）
    "mkfs",  # 	make filesystem，创建文件系统，通常涉及磁盘格式化
    "dd if=",  # if 表示 input file；dd 用于底层数据复制与转换，可能涉及磁盘操作
    "> /dev/sda",  # 输出重定向到磁盘设备（直接向磁盘设备写入数据，可能破坏原有数据）
]
DENY_FILES = [
    ".env",  # 环境变量配置文件
]

# 权限规则 列表
PERMISSION_RULES = [
    {
        "tools": ["write_file"],
        "check": lambda args: Path(args["path"]).name == "note.md",  # Path(路径).name 获取文件名
        "message": "修改学习笔记需要确认",
    },
    {
        "tools": ["write_file"],
        "check": lambda aa: Path(aa["path"]).name == "code.py",
        "message": "修改源代码需要确认",
    }
]

# 拒绝列表检查，检查一条命令/文件名是否包含明确禁止的内容，输出具体违背了哪条
def check_deny_list(tool_name: str, args: dict) -> str | None:    
    if tool_name in ["read_file", "write_file"]:
        # 从路径中提取文件名，是否有拒绝执行的文件名
        file_name = Path(args["path"]).name.lower()
        if file_name in DENY_FILES:
            return f"Blocked:'{file_name}' is on the deny list"
    elif tool_name == "bash":
    # 是否有拒绝执行的指令
        for pattern in DENY_COMMANDS:
            if pattern in args["command"]:
                return f"Blocked:'{pattern}' is on the deny list"
    return None


# 判断是否需要询问用户审批
def check_rules(tool_name: str, args: dict) -> str | None:
    # 1. 遍历 PERMISSION_RULES
    for rule in PERMISSION_RULES:
        # 短路求值，第一个False后面不会执行。高效的同时，防止后面找不到工具而报错
        # 判断工具名称和工具参数是否同时满足规则：有这个工具 且 文件名相同
        if tool_name in rule["tools"] and rule["check"](args):
            return rule["message"]
    return None

# 询问用户是否允许
def ask_user(tool_name: str, args: dict, reason: str) -> str:
    print(f"\n{reason}")  # 输出需要审批的内容（原因）
    print(f"Tool: {tool_name}({args})")  # 具体是哪个工具（名称、参数）
    choice = input("Allow? [y/n]").strip().lower()  # strip()去除字符串首尾的空白字符；lower()小写
    return "allow" if choice in ["y", "yes"] else "deny"


# 整合三个权限函数：检查权限，是否可以执行
def check_permission(block) -> bool:  # -> bool 意思是返回值类型是bool    
    
    ret_deny = check_deny_list(block.name, block.input)
    if ret_deny is not None:
        print(ret_deny)
        return False
    
    ret_rule = check_rules(block.name, block.input)
    if ret_rule is not None:
        ret_ask = ask_user(block.name, block.input, ret_rule)
        if ret_ask == "deny":
            return False
        
    return True


# ———————— S04 ————————
# 钩子注册表
HOOKS = {
    "UserPromptSubmit":[],
    "PreToolUse":[],
    "PostToolUse":[],
    "Stop":[],
}

# 注册函数：将回调函数(callback)添加到对应事件的列表中
def register_hook(event: str, callback):
    HOOKS[event].append(callback)


# messages 列表 存放多个字典 谁、说了什么
def agent_loop(messages:list):
    while True:
        # client 理解成 Python 代码和模型服务之间的中介。替你的程序发请求，再把模型服务返回的结果交回来。
        # response 就是这次请求从模型处拿回来的结果
        response = client.messages.create(
            model=MODEL, system=SYSTEM, 
            messages=messages,  #最开始用的是输入的messages，后面用的是不断添加的那个列表
            tools=TOOLS, max_tokens=8000,
        )
        messages.append({"role":"assistant", "content": response.content})  #assistant 模型

        # 结束
        if response.stop_reason != "tool_use":
            return
        
        results = []
        for block in response.content:   # 内容块
            if block.type == "tool_use":
                
                #权限检查 不通过的情况
                if not check_permission(block):
                    results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": "Permission denied.",
                        }
                    )
                    continue
                
                handler = TOOL_HANDLERS[block.name]  # 调用的tool函数对象
                # block.input与TOOLS的input_schema里的参数相对应
                # **是解包字典为关键字参数，key作为参数名，value作为参数值
                output = handler(**block.input)  # 工具运行结果
                results.append({
                    "type":"tool_result",
                    "tool_use_id":block.id,
                    "content":output,
                })
        messages.append({"role":"user", "content":results})  #user可以理解为调用方
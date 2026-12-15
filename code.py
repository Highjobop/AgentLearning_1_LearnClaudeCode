# MODEL = 
# SYSTEM =   #系统指令（比如 你是一个编程助手）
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
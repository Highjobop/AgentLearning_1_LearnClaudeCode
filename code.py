# MODEL = 
# SYSTEM =   #系统指令（比如 你是一个编程助手）
# TOOLS = 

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
        messages.append({"role":"user", "content": response.content})  #user可以理解为调用方

        # 结束
        if response.stop_reason != "tool_use":
            return
        
        results = []
        for block in response.content:   # 内容块
            if block.type == "tool_use":
                output = run_bash(block.input["command"])  # 工具运行的结果  command是key
                results.append({
                    "type":"tool_result",
                    "tool_use_id":block.id,
                    "content":output,
                })
        messages.append({"role":"user", "content":results})  #user可以理解为调用方
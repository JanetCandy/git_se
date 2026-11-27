import os
import json
from datetime import datetime
from openai import OpenAI

client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY", "your-api-key"))

# 1. 定義實際的 Python 工具函式
def get_current_time() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def calculate_expression(expression: str) -> str:
    try:
        # 僅允許基礎四則運算以策安全
        allowed = set("0123456789+-*/(). ")
        if not all(c in allowed for c in expression):
            return "錯誤：包含不允許的字元"
        return str(eval(expression))
    except Exception as e:
        return f"計算錯誤: {e}"

# 2. 告訴模型有哪些工具可用（JSON Schema 規格）
TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "get_current_time",
            "description": "取得系統目前的日期與時間",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_expression",
            "description": "計算數學四則運算表達式，例如 '125 * 48'",
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {"type": "string", "description": "數學算式"}
                },
                "required": ["expression"]
            }
        }
    }
]

AVAILABLE_FUNCTIONS = {
    "get_current_time": get_current_time,
    "calculate_expression": calculate_expression,
}

if __name__ == "__main__":
    messages = [{"role": "user", "content": "現在幾點？另外幫我算 384 * 27 是多少？"}]

    # 第一次呼叫：模型決定要使用工具
    res = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        tools=TOOLS_SCHEMA
    )
    msg = res.choices[0].message
    messages.append(msg)

    # 執行模型要求的所有工具
    if msg.tool_calls:
        for tool_call in msg.tool_calls:
            func_name = tool_call.function.name
            func_args = json.loads(tool_call.function.arguments)
            print(f"[系統執行工具] {func_name}({func_args})")

            result = AVAILABLE_FUNCTIONS[func_name](**func_args)
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": result
            })

        # 第二次呼叫：模型根據工具回傳結果整理最終答案
        final_res = client.chat.completions.create(model="gpt-4o-mini", messages=messages)
        print("\n[最終回覆]\n", final_res.choices[0].message.content)
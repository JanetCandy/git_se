import os
import json
from datetime import datetime
from openai import OpenAI

client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY", "your-api-key"))

# --- 模擬本地知識庫與工具 ---
LOCAL_NOTES = {
    "chapter1": "第一章：LLM API 是無狀態的文字預測介面。",
    "chapter2": "第二章：透過維護 messages 陣列實現多輪記憶。",
    "chapter3": "第三章：Tool Calling 讓模型輸出結構化參數交由外部程式執行。",
    "chapter4": "第四章：Agent 是將 LLM 放入 while 迴圈，具備自主規劃與迭代能力。"
}

def read_book_chapter(chapter_key: str) -> str:
    return LOCAL_NOTES.get(chapter_key, f"找不到章節 '{chapter_key}'，可用章節：{list(LOCAL_NOTES.keys())}")

def save_appendix(filename: str, content: str) -> str:
    with open(filename, "w", encoding="utf-8") as f:
        f.write(content)
    return f"已成功將內容寫入檔案：{filename}"

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "read_book_chapter",
            "description": "讀取《從 LLM 到 Agent》書中的特定章節摘要",
            "parameters": {
                "type": "object",
                "properties": {
                    "chapter_key": {"type": "string", "description": "章節代號，如 chapter1 ~ chapter4"}
                },
                "required": ["chapter_key"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "save_appendix",
            "description": "將整理好的附錄內容存成 Markdown 檔案",
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {"type": "string", "description": "檔案名稱，例如 appendix.md"},
                    "content": {"type": "string", "description": "完整的 Markdown 內容"}
                },
                "required": ["filename", "content"]
            }
        }
    }
]

TOOL_MAP = {
    "read_book_chapter": read_book_chapter,
    "save_appendix": save_appendix
}

def run_agent(goal: str, max_steps: int = 8) -> str:
    messages = [
        {
            "role": "system",
            "content": (
                "你是一個自主執行的技術寫作 Agent。請善用工具逐步達成使用者目標。"
                "每次收到工具結果後，判斷是否還需要呼叫其他工具；若所有步驟皆完成，請直接輸出總結。"
            )
        },
        {"role": "user", "content": goal}
    ]

    for step in range(1, max_steps + 1):
        print(f"\n--- Agent 思考迴圈 Step {step} ---")
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            tools=TOOLS
        )
        msg = response.choices[0].message
        messages.append(msg)

        # 終止條件：模型不再呼叫任何工具，代表任務已完成
        if not msg.tool_calls:
            print("[Agent 決定結束任務]")
            return msg.content

        # 執行模型決定的所有工具呼叫
        for call in msg.tool_calls:
            fn_name = call.function.name
            fn_args = json.loads(call.function.arguments)
            print(f"  -> 呼叫工具: {fn_name} | 參數: {fn_args}")

            if fn_name in TOOL_MAP:
                observation = TOOL_MAP[fn_name](**fn_args)
            else:
                observation = f"錯誤：未知的工具 {fn_name}"

            print(f"  <- 工具回傳: {observation[:80]}...")
            messages.append({
                "role": "tool",
                "tool_call_id": call.id,
                "content": str(observation)
            })

    return "已達到最大執行步數上限（max_steps），強制終止以避免無窮迴圈。"

if __name__ == "__main__":
    task = (
        "請幫我依序讀取 chapter1 到 chapter4 的內容，"
        "然後幫我撰寫一份《附錄：從 LLM 到 Agent 學習循環與實作指南》，"
        "並呼叫 save_appendix 存成 appendix_generated.md。"
    )
    final_output = run_agent(task)
    print("\n================ 最終任務報告 ================\n")
    print(final_output)
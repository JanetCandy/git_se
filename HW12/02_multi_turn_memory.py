import os
from openai import OpenAI

client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY", "your-api-key"))

class ChatSession:
    def __init__(self, system_prompt: str):
        self.messages = [{"role": "system", "content": system_prompt}]

    def send(self, user_input: str) -> str:
        # 1. 將使用者訊息加入歷史紀錄
        self.messages.append({"role": "user", "content": user_input})

        # 2. 將完整歷史紀錄送給 LLM
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=self.messages
        )
        assistant_reply = response.choices[0].message.content

        # 3. 將 AI 回覆也存回歷史紀錄，形成記憶
        self.messages.append({"role": "assistant", "content": assistant_reply})
        return assistant_reply

if __name__ == "__main__":
    bot = ChatSession("你是一位協助學生學習 Agent 架構的導師。")
    print("AI:", bot.send("你好，我正在做第 12 週的 Agent 作業。"))
    print("AI:", bot.send("我剛剛說我在做第幾週的作業？"))  # 這次就能正確回答「第 12 週」
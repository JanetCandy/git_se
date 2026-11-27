import os
from openai import OpenAI

# 支援 OpenAI 或任何相容 OpenAI 格式的 API（如 Ollama、Groq、Gemini OpenAI 相容端點）
client = OpenAI(
    api_key=os.environ.get("OPENAI_API_KEY", "your-api-key"),
    # base_url="https://api.groq.com/openai/v1"  # 若使用 Groq 可取消註解
)

def ask_llm(prompt: str) -> str:
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "你是一位精簡專業的軟體工程助教。"},
            {"role": "user", "content": prompt}
        ],
        temperature=0.3
    )
    return response.choices[0].message.content

if __name__ == "__main__":
    print("第一次問：", ask_llm("請用一句話解釋什麼是 API？"))
    print("第二次問：", ask_llm("我剛剛問了你什麼？"))  # 模型會回答不知道，證明它是「無狀態」的
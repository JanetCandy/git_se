# LLM Cost Guard

零外部依賴的 AI API 成本守衛與路由代理（Python 3 標準函式庫 + SQLite）。

## 啟動與測試

```bash
# 離線模擬模式（不打真實上游）
python3 guard.py

# 接真實 OpenAI 相容端點
UPSTREAM_BASE_URL=[https://api.openai.com/v1](https://api.openai.com/v1) python3 guard.py

# 執行測試
python3 -m unittest test_guard.py -v
# 即時聊天室 (SSE + REST)

使用 Python 3 標準函式庫實作的多房間即時聊天室，支援 Server-Sent Events（SSE）推送與歷史訊息增量查詢。

## 啟動與測試

```bash
python3 server.py
# 開啟 [http://127.0.0.1:8795](http://127.0.0.1:8795)

python3 -m unittest test_chat.py -v
```
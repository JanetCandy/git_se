# NQU SIS 校務系統模擬版

使用 Python 標準函式庫（`http.server` + `sqlite3`）打造的金門大學校務系統模擬專案，方便搭配 AI 或 `opencode` 進行迭代。

## 啟動與測試

```bash
python3 app.py
# 開啟瀏覽器造訪 [http://127.0.0.1:8080](http://127.0.0.1:8080)

python3 -m unittest test_app.py -vs
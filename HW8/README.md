# DiffRisk Guard

零外部依賴的 Git Diff 風險與機敏資訊審計工具（Python 3 標準函式庫 + SQLite）。

## 使用方式

```bash
# 掃描暂存區，若達 HIGH 則回傳 exit code 2（適合 pre-commit / CI）
python3 scanner.py --staged --fail-on HIGH

# 輸出 JSON 供 opencode / Agent 判斷是否放行
python3 scanner.py --base origin/main --json

# 啟動本地儀表板
python3 server.py

# 執行單元測試
python3 -m unittest test_scanner.py -v
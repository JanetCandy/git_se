# Docker 使用紀錄與多語言微服務專案

本專案使用 **Docker** 與 **Docker Compose** 建置一個多語言微服務系統，包含：
- **Nginx**：單一對外入口（`8080:80`）與反向代理（`/api/`、`/node/`、`/rust/`、`/`）
- **PostgreSQL 16**：持久化關聯式資料庫（Volume `pgdata`）
- **Python (FastAPI)**：REST API、PostgreSQL 讀寫、跨服務彙整
- **Node.js (Express)**：執行環境與節點資訊服務
- **Rust (Axum)**：多階段建置（Multi-stage build）數值運算微服務
- **Web 介面**：簡易前端控制台，展示健康檢查、跨服務呼叫與資料庫 CRUD

---

## Docker 核心觀念與常用指令紀錄

| 類別 | 指令 | 說明 |
| --- | --- | --- |
| 映像檔建置 | `docker build -t my-app .` | 依 `Dockerfile` 建置映像檔 |
| 容器生命週期 | `docker ps -a` / `docker logs -f <name>` | 查看容器狀態與即時日誌 |
| 編排啟動 | `docker compose up -d --build` | 建置並於背景啟動所有服務 |
| 編排停止 | `docker compose down -v` | 停止並移除容器、網路（加 `-v` 會連同 Volume 清除） |
| 清理資源 | `docker system prune -f` | 清理未使用的快取與停止容器 |

---

## 啟動與驗證

```bash
docker compose up -d --build
docker compose ps
```

開啟瀏覽器前往 `http://localhost:8080`，或以 CLI 驗證：

```bash
curl -s http://localhost:8080/api/health
curl -s http://localhost:8080/node/info
curl -s "http://localhost:8080/rust/compute?n=100"
curl -s -X POST http://localhost:8080/api/notes \
  -H "Content-Type: application/json" \
  -d '{"title":"Docker","content":"Compose up OK"}'
curl -s http://localhost:8080/api/notes
```

---

## 設計重點

1. **內部網路隔離**：只有 `nginx` 映射主機埠 `8080`，其餘服務皆在 `ms_net` 橋接網路內透過服務名稱互連。
2. **健康檢查依賴**：`api-python` 透過 `healthcheck` 等待 `db` 就緒後再啟動。
3. **Rust 多階段建置**：建置期使用 `rust:1.83-alpine`，執行期僅複製編譯好的二進位檔至 `alpine:3.20`，縮小最終映像檔體積。
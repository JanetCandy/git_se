# 從 LLM API 到 Agent：實戰學習與程式碼範例

本專案透過 **「對話 → 寫程式 → 對話 → 寫書」** 的迭代循環，從零拆解大型語言模型（LLM）如何從無狀態 API 演進為具備工具呼叫（Tool Calling）與自主迴圈（Agent Loop）的系統。

## 學習循環方法論

1. **寫書（建立全貌）**：在對領域尚不熟悉時，先梳理架構與資料流，建立章節地圖。
2. **寫程式（驗證細節）**：不依賴高階框架，以原生 Python 實作最小可行程式（MVP），觀察實際 Request / Response 與狀態變化。
3. **AI 對話（拆解卡點）**：針對執行結果、異常行為或設計取捨進行精準追問與除錯。
4. **回寫修訂（深化體系）**：將實作踩坑經驗與修正邏輯補回書稿與附錄，完成一輪認知升級。

## 檔案結構

- `01_basic_llm_api.py`：無狀態的單次 LLM API 呼叫，驗證模型本身不保存歷史狀態。
- `02_multi_turn_memory.py`：在應用程式端維護 `messages` 歷史陣列，實現多輪對話記憶。
- `03_tool_calling.py`：定義工具 Schema 與本地函式，讓模型輸出結構化呼叫請求並由程式回傳執行結果。
- `04_mini_agent_loop.py`：將工具呼叫放入具備 `max_steps` 上限的 `while` 迴圈，實作基本的自主 Agent 執行流程。
- `appendix_prompts.md`：書本附錄，收錄學習閉環說明、各階段 Prompt 範本與自我檢核清單。
- `requirements.txt`：Python 套件依賴清單。

## 環境設定與執行方式

### 1. 安裝依賴
```bash
pip install -r requirements.txt
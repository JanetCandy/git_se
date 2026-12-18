# 網站三層測試專案（Unit + System API + Playwright E2E）

## 1. 單元測試（Rust Server）
```bash
cargo test
```

## 2. 啟動 Server
```bash
cargo run
```

## 3. 安裝測試依賴（另開終端機）
```bash
pip install -r requirements-test.txt
playwright install chromium
```

## 4. 系統測試（Web API）
```bash
pytest tests/system/test_api.py -v
```

## 5. E2E 測試（無頭瀏覽器）
```bash
pytest tests/e2e/test_ui.py -v
```
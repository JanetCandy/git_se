# mycurl

使用 Python 標準函式庫實作的簡易 `curl` 命令列工具，無需安裝任何第三方套件。

## 使用方式

```bash
# 基本 GET 請求
python3 mycurl.py [https://httpbin.org/get](https://httpbin.org/get)

# 僅顯示回應標頭 (HEAD)
python3 mycurl.py -I [https://example.com](https://example.com)

# 顯示回應標頭與內容
python3 mycurl.py -i [https://example.com](https://example.com)

# POST JSON 資料
python3 mycurl.py -X POST -H "Content-Type: application/json" -d '{"hello":"world"}' [https://httpbin.org/post](https://httpbin.org/post)

# 從檔案讀取請求內容
python3 mycurl.py -X POST -d @data.json [https://httpbin.org/post](https://httpbin.org/post)

# 下載檔案
python3 mycurl.py -o output.html [https://example.com](https://example.com)
python3 mycurl.py -O [https://example.com/file.txt](https://example.com/file.txt)

# 跟隨重新導向、詳細模式、略過 SSL 驗證
python3 mycurl.py -L -v -k [https://example.com](https://example.com)

# Basic 認證
python3 mycurl.py -u user:pass [https://httpbin.org/basic-auth/user/pass](https://httpbin.org/basic-auth/user/pass)
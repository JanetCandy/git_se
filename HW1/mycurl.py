#!/usr/bin/env python3
import argparse
import base64
import http.client
import json
import os
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Dict, List, Optional, Tuple


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """預設不自動跟隨 3xx 重新導向，模擬 curl 的預設行為。"""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def parse_headers(header_list: Optional[List[str]]) -> Dict[str, str]:
    headers: Dict[str, str] = {}
    if not header_list:
        return headers
    for item in header_list:
        if ":" not in item:
            print(f"Warning: 忽略無效的標頭格式 '{item}' (應為 'Key: Value')", file=sys.stderr)
            continue
        key, value = item.split(":", 1)
        headers[key.strip()] = value.strip()
    return headers


def normalize_url(url: str) -> str:
    if not url.startswith(("http://", "https://")):
        return "http://" + url
    return url


def build_body(data_list: Optional[List[str]], headers: Dict[str, str]) -> Optional[bytes]:
    if not data_list:
        return None
    raw_data = "&".join(data_list) if len(data_list) > 1 else data_list[0]

    # 支援 @filename 讀取檔案內容
    if raw_data.startswith("@") and len(raw_data) > 1:
        filepath = raw_data[1:]
        if not os.path.exists(filepath):
            print(f"mycurl: 找不到檔案 '{filepath}'", file=sys.stderr)
            sys.exit(1)
        with open(filepath, "rb") as f:
            return f.read()

    # 若未指定 Content-Type 且看起來不是 JSON，預設為 application/x-www-form-urlencoded
    has_ct = any(k.lower() == "content-type" for k in headers)
    if not has_ct:
        stripped = raw_data.strip()
        if not (stripped.startswith("{") or stripped.startswith("[")):
            headers["Content-Type"] = "application/x-www-form-urlencoded"

    return raw_data.encode("utf-8")


def format_request_headers(method: str, url: str, headers: Dict[str, str]) -> str:
    parsed = urllib.parse.urlparse(url)
    path = parsed.path or "/"
    if parsed.query:
        path += f"?{parsed.query}"
    lines = [f"> {method} {path} HTTP/1.1", f"> Host: {parsed.netloc}"]
    for k, v in headers.items():
        lines.append(f"> {k}: {v}")
    lines.append(">")
    return "\n".join(lines)


def format_response_headers(status: int, reason: str, headers, prefix: str = "") -> str:
    lines = [f"{prefix}HTTP/1.1 {status} {reason}"]
    for k, v in headers.items():
        lines.append(f"{prefix}{k}: {v}")
    lines.append(prefix)
    return "\n".join(lines)


def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mycurl",
        description="類似 curl 的命令列 HTTP 工具 (Python 標準函式庫實作)",
    )
    parser.add_argument("url", help="目標 URL")
    parser.add_argument("-X", "--request", default=None, help="指定 HTTP 方法 (GET, POST, PUT, DELETE...)")
    parser.add_argument("-H", "--header", action="append", help="自訂 HTTP 標頭，例如 'Content-Type: application/json'")
    parser.add_argument("-d", "--data", action="append", help="傳送 HTTP POST/PUT 資料 (支援 @file)")
    parser.add_argument("-o", "--output", help="將回應內容寫入指定檔案")
    parser.add_argument("-O", "--remote-name", action="store_true", help="使用 URL 中的檔名儲存回應")
    parser.add_argument("-i", "--include", action="store_true", help="在輸出中包含回應標頭")
    parser.add_argument("-I", "--head", action="store_true", help="僅傳送 HEAD 請求並顯示標頭")
    parser.add_argument("-L", "--location", action="store_true", help="自動跟隨 3xx 重新導向")
    parser.add_argument("-k", "--insecure", action="store_true", help="略過 SSL 憑證驗證")
    parser.add_argument("-u", "--user", help="Basic 認證，格式為 user:password")
    parser.add_argument("-A", "--user-agent", default="mycurl/1.0", help="自訂 User-Agent")
    parser.add_argument("-v", "--verbose", action="store_true", help="顯示詳細請求與回應標頭")
    parser.add_argument("-s", "--silent", action="store_true", help="靜音模式，不顯示錯誤訊息")
    parser.add_argument("--max-time", type=float, default=30.0, help="請求逾時秒數 (預設 30)")
    return parser


def send_request(args: argparse.Namespace) -> Tuple[int, str, http.client.HTTPMessage, bytes]:
    url = normalize_url(args.url)
    headers = parse_headers(args.header)

    if not any(k.lower() == "user-agent" for k in headers):
        headers["User-Agent"] = args.user_agent

    if args.user:
        token = base64.b64encode(args.user.encode("utf-8")).decode("ascii")
        headers["Authorization"] = f"Basic {token}"

    body = build_body(args.data, headers)

    # 決定 HTTP 方法
    if args.request:
        method = args.request.upper()
    elif args.head:
        method = "HEAD"
    elif body is not None:
        method = "POST"
    else:
        method = "GET"

    req = urllib.request.Request(url, data=body, headers=headers, method=method)

    # 設定 SSL 與 Redirect Handler
    handlers = []
    if args.insecure:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        handlers.append(urllib.request.HTTPSHandler(context=ctx))
    if not args.location:
        handlers.append(NoRedirectHandler())

    opener = urllib.request.build_opener(*handlers)

    if args.verbose:
        print(format_request_headers(method, url, headers), file=sys.stderr)

    try:
        with opener.open(req, timeout=args.max_time) as resp:
            status = resp.status
            reason = resp.reason
            resp_headers = resp.headers
            resp_body = b"" if method == "HEAD" else resp.read()
            return status, reason, resp_headers, resp_body
    except urllib.error.HTTPError as e:
        resp_body = b"" if method == "HEAD" else e.read()
        return e.code, e.reason, e.headers, resp_body


def determine_output_path(args: argparse.Namespace) -> Optional[str]:
    if args.output:
        return args.output
    if args.remote_name:
        parsed = urllib.parse.urlparse(normalize_url(args.url))
        name = os.path.basename(parsed.path)
        return name if name else "index.html"
    return None


def main(argv: Optional[List[str]] = None) -> int:
    parser = create_parser()
    args = parser.parse_args(argv)

    try:
        status, reason, resp_headers, resp_body = send_request(args)
    except urllib.error.URLError as e:
        if not args.silent:
            print(f"mycurl: 連線失敗 - {e.reason}", file=sys.stderr)
        return 1
    except TimeoutError:
        if not args.silent:
            print("mycurl: 請求逾時", file=sys.stderr)
        return 28
    except Exception as e:
        if not args.silent:
            print(f"mycurl: 發生錯誤 - {e}", file=sys.stderr)
        return 1

    if args.verbose:
        print(format_response_headers(status, reason, resp_headers, prefix="< "), file=sys.stderr)

    out_path = determine_output_path(args)
    if out_path:
        with open(out_path, "wb") as f:
            f.write(resp_body)
        if args.include or args.head:
            print(format_response_headers(status, reason, resp_headers))
    else:
        if args.include or args.head:
            print(format_response_headers(status, reason, resp_headers))
        if not args.head and resp_body:
            # 嘗試以 UTF-8 輸出，失敗則寫入原始位元組
            try:
                sys.stdout.write(resp_body.decode("utf-8"))
                if not resp_body.endswith(b"\n"):
                    sys.stdout.write("\n")
            except UnicodeDecodeError:
                sys.stdout.buffer.write(resp_body)

    return 0


if __name__ == "__main__":
    sys.exit(main())
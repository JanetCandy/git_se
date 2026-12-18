# Edge Bookmark Hub (Cloudflare Workers)

## 本機測試與部署

```bash
npm install
npx wrangler login
npx wrangler dev      # 本機預覽
npx wrangler deploy   # 部署至 Cloudflare Workers，終端機會印出 *.workers.dev 網址
```

## 備註
- 範例中的 `memoryItems` 僅供快速驗證；若需要跨請求持久化，可改接 Cloudflare D1 或 KV。
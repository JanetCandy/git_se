const HTML = `<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Edge Bookmark Hub — Cloudflare Workers</title>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; max-width: 780px; margin: 40px auto; padding: 0 16px; background: #0f172a; color: #e2e8f0; }
    .card { background: #1e293b; border-radius: 10px; padding: 20px; margin-bottom: 18px; }
    .row { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 12px; }
    input { flex: 1; min-width: 180px; padding: 9px 12px; border-radius: 6px; border: 1px solid #475569; background: #0f172a; color: #fff; }
    button { padding: 9px 14px; border: none; border-radius: 6px; background: #38bdf8; color: #0f172a; font-weight: 700; cursor: pointer; }
    button.del { background: #ef4444; color: #fff; }
    ul { list-style: none; padding: 0; margin: 0; }
    li { display: flex; justify-content: space-between; align-items: center; padding: 10px 0; border-bottom: 1px solid #334155; gap: 12px; }
    a { color: #7dd3fc; text-decoration: none; }
    .meta { font-size: 12px; color: #94a3b8; }
  </style>
</head>
<body>
  <h1>Edge Bookmark Hub</h1>
  <p class="meta">Cloudflare Workers 邊緣應用範例（含 /api/health 與 /api/items 端點）</p>

  <div class="card">
    <div class="row">
      <input id="titleInput" placeholder="連結標題（例如：MDN Web Docs）" />
      <input id="urlInput" placeholder="網址（例如：https://developer.mozilla.org）" />
      <button onclick="addItem()">新增</button>
    </div>
    <div id="statusText" class="meta">載入中...</div>
  </div>

  <div class="card">
    <ul id="list"></ul>
  </div>

  <script>
    async function refresh() {
      const [hRes, iRes] = await Promise.all([fetch("/api/health"), fetch("/api/items")]);
      const health = await hRes.json();
      const items = await iRes.json();
      document.getElementById("statusText").textContent =
        `Edge Status: ${health.status} | Region: ${health.colo || "local"} | 筆數: ${items.length}`;

      const ul = document.getElementById("list");
      ul.innerHTML = items.map(it => `
        <li>
          <div>
            <a href="${escapeAttr(it.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(it.title)}</a>
            <div class="meta">${escapeHtml(it.url)}</div>
          </div>
          <button class="del" onclick="removeItem('${it.id}')">刪除</button>
        </li>
      `).join("");
    }

    async function addItem() {
      const title = document.getElementById("titleInput").value.trim();
      const url = document.getElementById("urlInput").value.trim();
      if (!title || !url) return;
      const res = await fetch("/api/items", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title, url }),
      });
      if (res.ok) {
        document.getElementById("titleInput").value = "";
        document.getElementById("urlInput").value = "";
        await refresh();
      }
    }

    async function removeItem(id) {
      await fetch(`/api/items/${encodeURIComponent(id)}`, { method: "DELETE" });
      await refresh();
    }

    function escapeHtml(s) {
      return String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
    }
    function escapeAttr(s) {
      const trimmed = String(s).trim();
      if (/^https?:\/\//i.test(trimmed)) return escapeHtml(trimmed);
      return "#";
    }

    refresh();
  </script>
</body>
</html>`;

const memoryItems = [
  { id: "1", title: "Cloudflare Workers Docs", url: "https://developers.cloudflare.com/workers/" },
  { id: "2", title: "GitHub Docs", url: "https://docs.github.com/" },
];

function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8" },
  });
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const path = url.pathname;

    if (path === "/api/health") {
      return jsonResponse({
        status: "ok",
        colo: request.cf?.colo || null,
        timestamp: new Date().toISOString(),
      });
    }

    if (path === "/api/items" && request.method === "GET") {
      return jsonResponse(memoryItems);
    }

    if (path === "/api/items" && request.method === "POST") {
      let body;
      try {
        body = await request.json();
      } catch {
        return jsonResponse({ error: "Invalid JSON" }, 400);
      }
      const title = String(body?.title || "").trim();
      const targetUrl = String(body?.url || "").trim();
      if (!title || !/^https?:\/\//i.test(targetUrl)) {
        return jsonResponse({ error: "title 與合法 http/https url 為必填" }, 400);
      }
      const item = {
        id: crypto.randomUUID().slice(0, 8),
        title,
        url: targetUrl,
      };
      memoryItems.unshift(item);
      return jsonResponse(item, 201);
    }

    const delMatch = path.match(/^\/api\/items\/([^/]+)$/);
    if (delMatch && request.method === "DELETE") {
      const id = decodeURIComponent(delMatch[1]);
      const idx = memoryItems.findIndex((x) => x.id === id);
      if (idx === -1) return jsonResponse({ error: "Not found" }, 404);
      memoryItems.splice(idx, 1);
      return new Response(null, { status: 204 });
    }

    return new Response(HTML, {
      headers: { "Content-Type": "text/html; charset=utf-8" },
    });
  },
};
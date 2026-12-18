const express = require("express");
const os = require("os");

const app = express();
const port = Number(process.env.PORT || 3000);

app.get("/health", (_req, res) => {
  res.json({ service: "worker-node", status: "ok" });
});

app.get("/info", (_req, res) => {
  res.json({
    service: "worker-node",
    runtime: `Node.js ${process.version}`,
    hostname: os.hostname(),
    uptimeSec: Math.floor(process.uptime()),
  });
});

app.listen(port, "0.0.0.0", () => {
  console.log(`worker-node listening on ${port}`);
});
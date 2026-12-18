import assert from "node:assert/strict";
import test from "node:test";

test("scoreDiff detects high risk tokens", async () => {
  const mod = await import("../src/index.ts");
  const report = mod.scoreDiff(["+const secret = '123'"]);
  assert.equal(report.level, "MEDIUM");
});
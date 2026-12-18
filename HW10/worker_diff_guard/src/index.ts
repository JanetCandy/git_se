export interface RiskReport {
  score: number;
  level: "LOW" | "MEDIUM" | "HIGH";
  matchedTokens: string[];
}

const HIGH_RISK_TOKENS = ["auth", "token", "secret", "migration", "schema", "rbac", "sql"] as const;

/**
 * 評估 unified diff 新增行的風險分數（零外部依賴）。
 */
export function scoreDiff(lines: string[]): RiskReport {
  const added = lines
    .filter((line) => line.startsWith("+") && !line.startsWith("+++"))
    .map((line) => line.slice(1).toLowerCase());
  const joined = added.join("\n");
  const matchedTokens = HIGH_RISK_TOKENS.filter((tok) => joined.includes(tok));
  const score = Math.min(100, added.length * 2 + matchedTokens.length * 25);
  const level: RiskReport["level"] = score >= 60 ? "HIGH" : score >= 25 ? "MEDIUM" : "LOW";
  return { score, level, matchedTokens };
}
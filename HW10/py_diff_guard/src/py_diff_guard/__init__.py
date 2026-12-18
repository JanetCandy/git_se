from dataclasses import dataclass
from typing import Iterable

HIGH_RISK_TOKENS = ("auth", "token", "secret", "migration", "schema", "rbac", "sql")


@dataclass(frozen=True)
class RiskReport:
    score: int
    level: str
    matched_tokens: tuple[str, ...]


def score_diff(lines: Iterable[str]) -> RiskReport:
    added = [line[1:].lower() for line in lines if line.startswith("+") and not line.startswith("+++")]
    joined = "\n".join(added)
    matched = tuple(tok for tok in HIGH_RISK_TOKENS if tok in joined)
    score = min(100, len(added) * 2 + len(matched) * 25)
    level = "HIGH" if score >= 60 else ("MEDIUM" if score >= 25 else "LOW")
    return RiskReport(score=score, level=level, matched_tokens=matched)
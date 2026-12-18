#!/usr/bin/env python3
import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from typing import Dict, List, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "risk_audit.db")

RULES: List[Dict[str, object]] = [
    {
        "id": "SECRET_KEY",
        "severity": "HIGH",
        "score": 35,
        "pattern": re.compile(r"(?i)(api[_-]?key|secret|token|password)\s*[:=]\s*['\"][A-Za-z0-9_\-]{12,}['\"]"),
        "desc": "疑似硬編碼金鑰或密碼",
    },
    {
        "id": "DANGEROUS_EXEC",
        "severity": "HIGH",
        "score": 30,
        "pattern": re.compile(r"\b(eval|exec)\s*\("),
        "desc": "使用動態執行函式 eval/exec",
    },
    {
        "id": "SQL_CONCAT",
        "severity": "MEDIUM",
        "score": 20,
        "pattern": re.compile(r"(?i)(SELECT|INSERT|UPDATE|DELETE).{0,40}(\+|f\"|f'|%s|\.format\()"),
        "desc": "疑似字串拼接 SQL，需確認是否參數化",
    },
    {
        "id": "BIND_ALL",
        "severity": "LOW",
        "score": 10,
        "pattern": re.compile(r"0\.0\.0\.0"),
        "desc": "監聽所有網路介面 (0.0.0.0)",
    },
]


@dataclass
class Finding:
    rule_id: str
    severity: str
    score: int
    file: str
    line: str
    desc: str


def get_conn(db_path: str = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str = DB_PATH) -> None:
    conn = get_conn(db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS audits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at REAL NOT NULL,
            target TEXT NOT NULL,
            risk_score INTEGER NOT NULL,
            level TEXT NOT NULL,
            findings_count INTEGER NOT NULL,
            report_json TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


def scan_diff_text(diff_text: str) -> Dict[str, object]:
    current_file = "<unknown>"
    findings: List[Finding] = []

    for raw_line in diff_text.splitlines():
        if raw_line.startswith("+++ b/"):
            current_file = raw_line[6:].strip()
            continue
        if not raw_line.startswith("+") or raw_line.startswith("+++"):
            continue
        added = raw_line[1:]
        for rule in RULES:
            pattern = rule["pattern"]
            if pattern.search(added):
                findings.append(
                    Finding(
                        rule_id=str(rule["id"]),
                        severity=str(rule["severity"]),
                        score=int(rule["score"]),
                        file=current_file,
                        line=added.strip()[:160],
                        desc=str(rule["desc"]),
                    )
                )

    total_score = min(100, sum(f.score for f in findings))
    if total_score >= 60:
        level = "HIGH"
    elif total_score >= 25:
        level = "MEDIUM"
    else:
        level = "LOW"

    return {
        "risk_score": total_score,
        "level": level,
        "findings_count": len(findings),
        "findings": [asdict(f) for f in findings],
    }


def get_git_diff(repo_path: str, staged: bool = False, base_ref: Optional[str] = None) -> str:
    cmd = ["git", "-C", repo_path, "diff"]
    if base_ref:
        cmd.append(base_ref)
    elif staged:
        cmd.append("--cached")
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "git diff 執行失敗")
    return proc.stdout


def save_audit(target: str, report: Dict[str, object], db_path: str = DB_PATH) -> int:
    init_db(db_path)
    conn = get_conn(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO audits (created_at, target, risk_score, level, findings_count, report_json)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            time.time(),
            target,
            int(report["risk_score"]),
            str(report["level"]),
            int(report["findings_count"]),
            json.dumps(report, ensure_ascii=False),
        ),
    )
    conn.commit()
    row_id = cur.lastrowid
    conn.close()
    return int(row_id)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Git Diff 風險與機敏資訊掃描器")
    parser.add_argument("--repo", default=".", help="目標 Git 倉庫路徑")
    parser.add_argument("--staged", action="store_true", help="僅掃描暂存區 (git diff --cached)")
    parser.add_argument("--base", default=None, help="比對基準分支或 commit，例如 origin/main")
    parser.add_argument("--file", dest="diff_file", default=None, help="直接讀取 diff 檔案掃描")
    parser.add_argument("--fail-on", choices=["LOW", "MEDIUM", "HIGH"], default="HIGH", help="超過指定風險等級回傳非零狀態碼")
    parser.add_argument("--json", action="store_true", help="以 JSON 格式輸出")
    args = parser.parse_args(argv)

    try:
        if args.diff_file:
            with open(args.diff_file, "r", encoding="utf-8") as f:
                diff_text = f.read()
            target = args.diff_file
        else:
            diff_text = get_git_diff(args.repo, staged=args.staged, base_ref=args.base)
            target = args.base or ("staged" if args.staged else "working-tree")
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    report = scan_diff_text(diff_text)
    audit_id = save_audit(target, report)
    report["audit_id"] = audit_id
    report["target"] = target

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"[{report['level']}] score={report['risk_score']}/100 findings={report['findings_count']} target={target}")
        for item in report["findings"]:
            print(f"  - ({item['severity']}) {item['rule_id']} @ {item['file']}: {item['desc']}")

    order = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}
    return 2 if order[str(report["level"])] >= order[args.fail_on] else 0


if __name__ == "__main__":
    sys.exit(main())
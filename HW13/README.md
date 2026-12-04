"""
check_proofs.py
搭配 lean-minilib 與 AI 學習 Lean 數學證明的自動化檢核腳本：
1. 掃描專案內所有 .lean 檔案，檢查是否殘留 `sorry` 或 `admit`
2. 執行 `lake build` 驗證 Kernel 型別檢查是否完全通過
3. 彙整並輸出每個檔案的證明完成狀態報告
"""

from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass
class LeanFileReport:
    path: Path
    theorem_count: int
    sorry_lines: list[int]
    admit_lines: list[int]

    @property
    def is_clean(self) -> bool:
        return len(self.sorry_lines) == 0 and len(self.admit_lines) == 0


def strip_lean_comments(source: str) -> str:
    """移除單行註解 (-- ...) 與巢狀塊狀註解 (/- ... -/)，避免誤判註解中的關鍵字。"""
    result: list[str] = []
    i = 0
    n = len(source)
    block_depth = 0

    while i < n:
        if block_depth == 0 and source[i : i + 2] == "--":
            while i < n and source[i] != "\n":
                i += 1
        elif source[i : i + 2] == "/-":
            block_depth += 1
            i += 2
        elif block_depth > 0 and source[i : i + 2] == "-/":
            block_depth -= 1
            i += 2
        else:
            if block_depth == 0:
                result.append(source[i])
            elif source[i] == "\n":
                result.append("\n")
            i += 1

    return "".join(result)


def inspect_lean_file(file_path: Path) -> LeanFileReport:
    """分析單一 .lean 檔案的定理數量與未完成標記。"""
    raw_text = file_path.read_text(encoding="utf-8")
    clean_text = strip_lean_comments(raw_text)
    lines = clean_text.splitlines()

    theorem_pattern = re.compile(r"^\s*(theorem|lemma|example)\b")
    sorry_pattern = re.compile(r"\bsorry\b")
    admit_pattern = re.compile(r"\badmit\b")

    theorem_count = 0
    sorry_lines: list[int] = []
    admit_lines: list[int] = []

    for idx, line in enumerate(lines, start=1):
        if theorem_pattern.search(line):
            theorem_count += 1
        if sorry_pattern.search(line):
            sorry_lines.append(idx)
        if admit_pattern.search(line):
            admit_lines.append(idx)

    return LeanFileReport(
        path=file_path,
        theorem_count=theorem_count,
        sorry_lines=sorry_lines,
        admit_lines=admit_lines,
    )


def run_lake_build(project_root: Path) -> tuple[bool, str]:
    """呼叫 `lake build` 交由 Lean Kernel 進行形式化型別檢查。"""
    lakefile_lean = project_root / "lakefile.lean"
    lakefile_toml = project_root / "lakefile.toml"
    if not (lakefile_lean.exists() or lakefile_toml.exists()):
        return False, "找不到 lakefile.lean 或 lakefile.toml，請確認是否在 Lean 專案根目錄執行。"

    try:
        proc = subprocess.run(
            ["lake", "build"],
            cwd=project_root,
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return False, "系統找不到 `lake` 指令，請確認 elan / Lean 4 已正確安裝並加入 PATH。"

    output = (proc.stdout + "\n" + proc.stderr).strip()
    return proc.returncode == 0, output


def main() -> int:
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
    lean_files = sorted(
        p for p in root.rglob("*.lean") if ".lake" not in p.parts
    )

    if not lean_files:
        print(f"[警告] 在 {root} 下找不到任何 .lean 檔案。")
        return 1

    print(f"=== Lean 證明檢核報告 ({root}) ===\n")
    reports = [inspect_lean_file(p) for p in lean_files]

    all_clean = True
    for rep in reports:
        rel_path = rep.path.relative_to(root)
        status = "PASS (無 sorry/admit)" if rep.is_clean else "INCOMPLETE"
        print(f"- {rel_path} | 定理/範例數: {rep.theorem_count} | 狀態: {status}")
        if rep.sorry_lines:
            all_clean = False
            print(f"    -> 發現 sorry 於第 {rep.sorry_lines} 行")
        if rep.admit_lines:
            all_clean = False
            print(f"    -> 發現 admit 於第 {rep.admit_lines} 行")

    print("\n=== 執行 lake build (Lean Kernel 型別檢查) ===")
    build_ok, build_output = run_lake_build(root)
    if build_output:
        print(build_output)

    print("\n=== 最終判定 ===")
    if build_ok and all_clean:
        print("[證明完畢] Kernel 型別檢查通過，且所有檔案均無 sorry / admit！")
        return 0
    if build_ok and not all_clean:
        print("[尚未完畢] 雖然編譯通過，但仍存在 sorry 或 admit 佔位符。")
        return 1

    print("[驗證失敗] lake build 未通過，請修正型別錯誤或未閉合的目標。")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
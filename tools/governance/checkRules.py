"""규칙 무결성 검사. git hook 과 CI 가 부른다.

    python3 tools/governance/checkRules.py staged            # pre-commit, pre-merge-commit
    python3 tools/governance/checkRules.py range <base> <head>  # pre-push, CI(PR)
    python3 tools/governance/checkRules.py tree [<rev>]      # CI(main), 손으로 전체 점검

막는 것(종료 코드 1)
====================

- 등록부에서 읽지 못한 줄, 같은 번호가 두 번 등록된 경우
- 번호가 R1 부터 끊김 없이 이어지지 않는 경우(폐지한 번호도 등록부에 남는다)
- 유효한 규칙이 등록한 문서에서 사라졌거나, 다른 문서에 있거나, 두 번 정의된 경우
- 등록부에 없는 번호를 문서가 쓰는 경우
- 폐지한 번호를 다시 정의한 경우, 폐지 기록과 등록부의 상태가 어긋난 경우
- 커밋된 원시 결과(results/ 아래 jsonl)를 지우거나 덮어쓴 경우(끝에 더하기만 허용, R10)

알리기만 하는 것(종료 코드 0)
=============================

- 규칙 문장이 바뀐 경우: 전후를 출력한다. 판단은 사람이 한다
- 판정 기준(criteria.md)과 실험 결과나 원고 수치가 한 커밋에 함께 바뀐 경우
- 사용자 승인이 필요한 파일(연구 방향, 판정 기준, 규칙, 에이전트 지침, 훅)이 바뀐 경우
- 근거 행렬이 가리키는 파일이 없는 경우

훅을 건너뛴 커밋(--no-verify)은 pre-push 와 CI 의 range 검사가 다시 잡는다.
"""

from __future__ import annotations

import fnmatch
import pathlib
import subprocess
import sys
from typing import Dict, List, Optional, Sequence, Tuple

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import governance as gv  # noqa: E402

ZERO = "0" * 40
INDEX = ":"  # git show ":path" 는 스테이징된 내용이다


def git(args: Sequence[str], check: bool = True) -> str:
    result = subprocess.run(
        ["git", *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace"
    )
    if check and result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} 실패: {result.stderr.strip()}")
    return result.stdout


def read(rev: str, path: str) -> Optional[str]:
    """rev 의 파일 내용. rev 가 INDEX 면 스테이징된 내용. 없으면 None."""
    spec = f":{path}" if rev == INDEX else f"{rev}:{path}"
    result = subprocess.run(
        ["git", "show", spec], stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace"
    )
    return result.stdout if result.returncode == 0 else None


def has_rev(rev: str) -> bool:
    return subprocess.run(["git", "rev-parse", "--verify", "-q", rev + "^{commit}"], stdout=subprocess.DEVNULL).returncode == 0


def files_with_marks(rev: str) -> List[str]:
    """``[Rn]`` 이 든 md 파일 목록."""
    args = ["grep", "-l"] + (["--cached"] if rev == INDEX else []) + ["-E", r"\[R[0-9]+\]"]
    args += [] if rev == INDEX else [rev]
    args += ["--", "*.md"]
    out = git(args, check=False)
    paths = []
    for line in out.splitlines():
        # rev 를 주면 "rev:path" 꼴로 나온다
        paths.append(line[len(rev) + 1:] if rev != INDEX and line.startswith(rev + ":") else line)
    return paths


def exists(rev: str, path: str) -> bool:
    if rev == INDEX:
        return bool(git(["ls-files", "--", path], check=False).strip())
    return bool(git(["ls-tree", "--name-only", rev, "--", path], check=False).strip())


class Report:
    def __init__(self) -> None:
        self.errors: List[str] = []
        self.notes: List[str] = []

    def error(self, message: str) -> None:
        self.errors.append(message)

    def note(self, message: str) -> None:
        self.notes.append(message)

    def print(self, label: str) -> int:
        for message in self.notes:
            print(f"[규칙 검사] 알림: {message}")
        for message in self.errors:
            print(f"[규칙 검사] 오류: {message}", file=sys.stderr)
        if self.errors:
            print(f"[규칙 검사] {label}: 오류 {len(self.errors)}건으로 막았습니다.", file=sys.stderr)
            return 1
        return 0


def collect_definitions(rev: str) -> Tuple[Dict[int, List[gv.RuleDefinition]], Dict[int, List[Tuple[str, int]]]]:
    definitions: Dict[int, List[gv.RuleDefinition]] = {}
    references: Dict[int, List[Tuple[str, int]]] = {}
    for path in files_with_marks(rev):
        if path in (gv.RULES, gv.RETIRED):
            continue
        text = read(rev, path) or ""
        defs, refs = gv.find_rule_marks(path, text)
        for d in defs:
            definitions.setdefault(d.number, []).append(d)
        for number, line in refs:
            references.setdefault(number, []).append((path, line))
    return definitions, references


def check_tree(rev: str, report: Report) -> Dict[int, gv.RuleDefinition]:
    """rev(또는 INDEX)의 규칙 무결성을 본다. 유효 규칙의 정의를 돌려준다(문장 비교용)."""
    registry_text = read(rev, gv.RULES)
    if registry_text is None:
        report.note(f"{gv.RULES} 가 없어 규칙 검사를 건너뜁니다.")
        return {}
    registry, bad = gv.parse_registry(registry_text)
    for row in bad:
        report.error(f"{gv.RULES}: 읽지 못한 줄 | {row} |")
    retired_text = read(rev, gv.RETIRED) or ""
    retired, bad_retired = gv.parse_retired(retired_text)
    for row in bad_retired:
        report.error(f"{gv.RETIRED}: 읽지 못한 줄 | {row} |")

    by_number: Dict[int, gv.RegisteredRule] = {}
    for rule in registry:
        if rule.number in by_number:
            report.error(f"R{rule.number} 이 등록부에 두 번 있습니다.")
        by_number[rule.number] = rule
        if rule.status not in ("유효", "폐지"):
            report.error(f"R{rule.number} 의 상태 '{rule.status}' 는 '유효' 나 '폐지' 여야 합니다.")
    if by_number:
        missing = [n for n in range(1, max(by_number) + 1) if n not in by_number]
        if missing:
            report.error("등록부 번호가 끊겼습니다: " + ", ".join(f"R{n}" for n in missing) + " 이 없습니다.")

    retired_numbers = {r.number for r in retired}
    for number in sorted(retired_numbers):
        rule = by_number.get(number)
        if rule is None:
            report.error(f"폐지 기록의 R{number} 이 등록부에 없습니다.")
        elif rule.status != "폐지":
            report.error(f"R{number} 은 폐지 기록에 있는데 등록부 상태가 '{rule.status}' 입니다.")
    for rule in registry:
        if rule.status == "폐지" and rule.number not in retired_numbers:
            report.error(f"R{rule.number} 은 폐지 상태인데 {gv.RETIRED} 에 사유와 날짜가 없습니다.")

    definitions, references = collect_definitions(rev)
    active: Dict[int, gv.RuleDefinition] = {}
    for number in sorted(set(definitions) | set(references)):
        if number not in by_number:
            places = [f"{d.path}:{d.line}" for d in definitions.get(number, [])]
            places += [f"{p}:{line}" for p, line in references.get(number, [])]
            report.error(f"등록부에 없는 R{number} 을 씁니다: " + ", ".join(places))
    for rule in registry:
        defs = definitions.get(rule.number, [])
        if rule.status == "폐지":
            for d in defs:
                report.error(f"폐지한 R{rule.number} 을 {d.path}:{d.line} 에서 다시 정의했습니다.")
            continue
        if rule.status != "유효":
            continue
        if not defs:
            report.error(f"유효한 R{rule.number}({rule.title}) 이 문서에서 사라졌습니다. 등록 위치: {rule.path}")
            continue
        if len(defs) > 1:
            report.error(f"R{rule.number} 이 여러 곳에 정의돼 있습니다: " + ", ".join(f"{d.path}:{d.line}" for d in defs))
        if defs[0].path != rule.path:
            report.error(f"R{rule.number} 이 등록 위치 {rule.path} 가 아니라 {defs[0].path}:{defs[0].line} 에 있습니다.")
        if not exists(rev, rule.path):
            report.error(f"R{rule.number} 의 등록 위치 {rule.path} 가 없습니다.")
        active[rule.number] = defs[0]

    check_evidence_files(rev, report)
    return active


def check_evidence_files(rev: str, report: Report) -> None:
    text = read(rev, gv.EVIDENCE)
    if text is None:
        return
    listing = git(["ls-files"] if rev == INDEX else ["ls-tree", "-r", "--name-only", rev], check=False).splitlines()
    tracked = set(listing)
    for entry in gv.parse_entries(text):
        for path in [p.strip().strip("`") for p in entry.get("파일").split(",") if p.strip()]:
            found = any(fnmatch.fnmatchcase(t, path) for t in listing) if "*" in path else path in tracked
            if not found:
                report.note(f"{entry.id} 의 근거 파일 {path} 가 없습니다.")


def compare_texts(before: Dict[int, gv.RuleDefinition], after: Dict[int, gv.RuleDefinition], report: Report) -> None:
    for number in sorted(set(before) & set(after)):
        if before[number].text != after[number].text:
            report.note(
                f"R{number} 문장이 바뀌었습니다. 사람이 판단합니다.\n"
                f"    전: {before[number].text}\n    후: {after[number].text}"
            )
    for number in sorted(set(after) - set(before)):
        report.note(f"R{number} 을 새로 등록했습니다: {after[number].text}")


def definitions_quiet(rev: str) -> Dict[int, gv.RuleDefinition]:
    if rev != INDEX and not has_rev(rev):
        return {}
    return check_tree(rev, Report())


def check_changed(paths: List[str], label: str, report: Report) -> None:
    if gv.CRITERIA in paths:
        mixed = [p for p in paths if gv.is_result_path(p)]
        if mixed:
            report.note(
                f"{label}: 판정 기준({gv.CRITERIA})과 결과/원고가 함께 바뀌었습니다. 판정 기준은 결과를 보기 전에 "
                "확정해야 합니다. 기준 변경을 따로 커밋하고 사용자 승인을 받으세요. 함께 바뀐 파일: " + ", ".join(mixed[:8])
            )
    protected = [p for p in paths if gv.is_protected(p)]
    if protected:
        report.note(f"{label}: 사용자 승인이 필요한 파일이 바뀌었습니다: " + ", ".join(protected))


def check_raw_results(base: str, new: str, label: str, report: Report) -> None:
    """원시 결과(results/ 아래 jsonl)는 지우거나 덮지 않는다(R10). 끝에 줄을 더하는 것만 허용한다."""
    if not has_rev(base):
        return
    args = ["diff", "--name-status", "--no-renames"]
    args += ["--cached", base] if new == INDEX else [base, new]
    for line in git(args, check=False).splitlines():
        parts = line.split("\t")
        if len(parts) < 2 or not gv.is_raw_result(parts[1]):
            continue
        status, path = parts[0], parts[1]
        if status.startswith("D"):
            report.error(f"{label}: 원시 결과 {path} 를 지웠습니다 ([R10]).")
        elif status.startswith("M"):
            before, after = read(base, path) or "", read(new, path) or ""
            if not after.startswith(before):
                report.error(f"{label}: 원시 결과 {path} 를 덮어썼습니다. 끝에 더하는 것만 됩니다 ([R10]).")


def run_staged() -> int:
    report = Report()
    after = check_tree(INDEX, report)
    before = definitions_quiet("HEAD")
    compare_texts(before, after, report)
    paths = git(["diff", "--cached", "--name-only"]).split()
    check_changed(paths, "이번 커밋", report)
    check_raw_results("HEAD", INDEX, "이번 커밋", report)
    return report.print("커밋")


def run_range(base: str, head: str) -> int:
    report = Report()
    after = check_tree(head, report)
    if base == ZERO or not has_rev(base):
        base = git(["merge-base", head, "origin/main"], check=False).strip() or ""
    if base:
        compare_texts(definitions_quiet(base), after, report)
        for commit in git(["rev-list", "--reverse", f"{base}..{head}"]).split():
            paths = git(["diff-tree", "--no-commit-id", "--name-only", "-r", "-m", commit]).split()
            check_changed(sorted(set(paths)), f"커밋 {commit[:8]}", report)
            check_raw_results(commit + "^1", commit, f"커밋 {commit[:8]}", report)
    return report.print("푸시")


def run_pre_push(stdin: str) -> int:
    status = 0
    for line in stdin.splitlines():
        parts = line.split()
        if len(parts) != 4 or parts[1] == ZERO:
            continue  # 지우는 푸시
        status |= run_range(parts[3], parts[1])
    return status


def main(argv: List[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    mode = argv[0]
    if mode == "staged":
        return run_staged()
    if mode == "range" and len(argv) == 3:
        return run_range(argv[1], argv[2])
    if mode == "pre-push":
        return run_pre_push(sys.stdin.read())
    if mode == "tree":
        report = Report()
        check_tree(argv[1] if len(argv) > 1 else "HEAD", report)
        return report.print("전체 점검")
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

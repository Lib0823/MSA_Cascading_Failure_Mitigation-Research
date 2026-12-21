"""연구 기준 문서(governance/)를 읽는 공용 파서.

훅(checkRules.py)과 연구 플랫폼(research-agent)이 같은 모양을 읽는다. 외부 패키지 없이 표준
라이브러리만 쓴다(맥 기본 python3 3.9 에서도 돈다).

문서 모양
=========

구조 파일(charter, evidence, scope, criteria)은 항목마다 이렇게 쓴다.

    ## <ID> <제목>
    - <키>: <값>
    - <키>: <값>

    (그 아래 자유 서술은 무시한다)

규칙 등록부(rules.md)와 폐지 기록(rules-retired.md)은 표다. 규칙 문장은 등록부가 가리키는 문서에
``- [R3] 문장`` 꼴의 목록 항목으로 적는다. 대괄호 없는 ``R3`` 는 규칙 번호로 보지 않는다(옛 검토
문서가 다른 뜻으로 R1, R2 를 쓴다).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

GOVERNANCE_DIR = "governance"
CHARTER = "governance/charter.md"
EVIDENCE = "governance/evidence.md"
SCOPE = "governance/scope.md"
CRITERIA = "governance/criteria.md"
RULES = "governance/rules.md"
RETIRED = "governance/rules-retired.md"

# 사용자(인범) 승인 없이 바꾸면 안 되는 파일. 훅은 바뀐 것을 알리기만 하고, 승인 확인은 플랫폼이 한다.
PROTECTED = (
    CHARTER,
    CRITERIA,
    RULES,
    RETIRED,
    "governance/agents/",
    ".githooks/",
    "tools/governance/",
    "CLAUDE.md",
)

# 판정 기준과 같은 커밋에 들어오면 경고하는 결과, 원고 경로(접두어).
RESULT_PREFIXES = (
    "code/experiment/results/",
    "code/chain/results/",
    "code/calibration/results/",
    "docs/paper/",
    "docs/decision-table.md",
    "governance/evidence.md",
)

ENTRY_RE = re.compile(r"^##\s+([A-Z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*)\s+(.*?)\s*$")
FIELD_RE = re.compile(r"^-\s+([^:：]+?)\s*[:：]\s*(.*?)\s*$")
RULE_DEF_RE = re.compile(r"^\s*(?:[-*]|\d+\.)\s+\**\[R(\d+)\]\**\s*(.+?)\s*$")
RULE_REF_RE = re.compile(r"\[R(\d+)\]")
TABLE_ROW_RE = re.compile(r"^\|(.+)\|\s*$")


@dataclass
class Entry:
    id: str
    title: str
    fields: Dict[str, str] = field(default_factory=dict)
    line: int = 0

    def get(self, key: str, default: str = "") -> str:
        return self.fields.get(key, default)


def parse_entries(text: str) -> List[Entry]:
    """``## ID 제목`` 아래 ``- 키: 값`` 목록을 읽는다. 첫 빈 줄이 아닌 다른 줄에서 필드 읽기를 멈춘다."""
    entries: List[Entry] = []
    current: Optional[Entry] = None
    reading = False
    for number, line in enumerate(text.splitlines(), start=1):
        match = ENTRY_RE.match(line)
        if match:
            current = Entry(id=match.group(1), title=match.group(2), line=number)
            entries.append(current)
            reading = True
            continue
        if line.startswith("#"):
            current, reading = None, False
            continue
        if current is None or not reading:
            continue
        field_match = FIELD_RE.match(line)
        if field_match:
            current.fields[field_match.group(1)] = field_match.group(2)
        elif line.strip() == "" and not current.fields:
            continue
        else:
            reading = False
    return entries


def parse_table(text: str) -> List[List[str]]:
    """마크다운 표의 데이터 줄을 칸 목록으로 돌려준다(머리 줄과 구분 줄은 뺀다)."""
    rows: List[List[str]] = []
    header_seen = False
    for line in text.splitlines():
        match = TABLE_ROW_RE.match(line.strip())
        if not match:
            header_seen = False
            continue
        cells = [cell.strip() for cell in match.group(1).split("|")]
        if all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells if cell):
            continue
        if not header_seen:
            header_seen = True
            continue
        rows.append(cells)
    return rows


@dataclass
class RegisteredRule:
    number: int
    path: str
    status: str
    title: str


@dataclass
class RetiredRule:
    number: int
    reason: str
    date: str


def _rule_number(cell: str) -> Optional[int]:
    match = re.fullmatch(r"\[?R(\d+)\]?", cell.strip().strip("`*"))
    return int(match.group(1)) if match else None


def parse_registry(text: str) -> Tuple[List[RegisteredRule], List[str]]:
    """등록부 표를 읽는다. 칸: 번호 | 파일 | 상태 | 제목. 읽지 못한 줄은 두 번째 값으로 돌려준다."""
    rules: List[RegisteredRule] = []
    bad: List[str] = []
    for cells in parse_table(text):
        if len(cells) < 4:
            bad.append(" | ".join(cells))
            continue
        number = _rule_number(cells[0])
        if number is None:
            bad.append(" | ".join(cells))
            continue
        rules.append(RegisteredRule(number, cells[1].strip("`"), cells[2], cells[3]))
    return rules, bad


def parse_retired(text: str) -> Tuple[List[RetiredRule], List[str]]:
    """폐지 기록 표를 읽는다. 칸: 번호 | 사유 | 날짜."""
    rules: List[RetiredRule] = []
    bad: List[str] = []
    for cells in parse_table(text):
        number = _rule_number(cells[0]) if cells else None
        if number is None or len(cells) < 3:
            bad.append(" | ".join(cells))
            continue
        rules.append(RetiredRule(number, cells[1], cells[2]))
    return rules, bad


@dataclass
class RuleDefinition:
    number: int
    path: str
    line: int
    text: str


def find_rule_marks(path: str, text: str) -> Tuple[List[RuleDefinition], List[Tuple[int, int]]]:
    """문서에서 규칙 정의(목록 항목 맨 앞의 ``[Rn]``)와 그 밖의 ``[Rn]`` 참조를 찾는다.

    코드 울타리(```) 안은 예시로 보고 건너뛴다.
    """
    definitions: List[RuleDefinition] = []
    references: List[Tuple[int, int]] = []
    fenced = False
    for number, line in enumerate(text.splitlines(), start=1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        match = RULE_DEF_RE.match(line)
        start = 0
        if match:
            definitions.append(RuleDefinition(int(match.group(1)), path, number, match.group(2)))
            start = match.end(1)
        for ref in RULE_REF_RE.finditer(line, start):
            references.append((int(ref.group(1)), number))
    return definitions, references


def is_result_path(path: str) -> bool:
    if path.startswith(RESULT_PREFIXES):
        return True
    return path.startswith("code/model/") and path.endswith((".json", ".jsonl"))


def is_raw_result(path: str) -> bool:
    """원시 실험 결과: results/ 폴더 아래의 jsonl(원장, trace, decisions)."""
    return "/results/" in "/" + path and path.endswith(".jsonl")


def is_protected(path: str) -> bool:
    return any(path == p or (p.endswith("/") and path.startswith(p)) for p in PROTECTED)

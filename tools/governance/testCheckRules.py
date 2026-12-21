"""checkRules.py 시험. 임시 저장소를 만들어 훅이 막을 것과 알릴 것을 확인한다.

    python3 -m unittest discover -s tools/governance -p 'test*.py'
"""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
CHECK = HERE / "checkRules.py"

REGISTRY_HEAD = "# 규칙 등록부\n\n| 번호 | 파일 | 상태 | 제목 |\n|---|---|---|---|\n"
RETIRED_HEAD = "# 폐지한 규칙\n\n| 번호 | 사유 | 날짜 |\n|---|---|---|\n"


class Repo:
    def __init__(self, root: pathlib.Path) -> None:
        self.root = root
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "test")

    def git(self, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=self.root, check=True, stdout=subprocess.PIPE, encoding="utf-8").stdout

    def write(self, path: str, text: str) -> None:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def commit(self, message: str = "c") -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "--no-verify", "-m", message)
        return self.git("rev-parse", "HEAD").strip()

    def check(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(CHECK), *args], cwd=self.root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8"
        )

    def staged(self) -> subprocess.CompletedProcess:
        self.git("add", "-A")
        return self.check("staged")


def registry(*rows: str) -> str:
    return REGISTRY_HEAD + "".join(row + "\n" for row in rows)


class CheckRulesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Repo(pathlib.Path(self.tmp.name))
        self.repo.write("governance/rules.md", registry("| R1 | CLAUDE.md | 유효 | 하나 |", "| R2 | CLAUDE.md | 유효 | 둘 |"))
        self.repo.write("governance/rules-retired.md", RETIRED_HEAD)
        self.repo.write("CLAUDE.md", "# 규칙\n\n- [R1] 첫 규칙.\n- [R2] 둘째 규칙. [R1] 을 따른다.\n")
        self.base = self.repo.commit("base")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_valid_tree_passes(self) -> None:
        result = self.repo.check("tree", "HEAD")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_missing_rule_blocks(self) -> None:
        self.repo.write("CLAUDE.md", "# 규칙\n\n- [R1] 첫 규칙.\n")
        result = self.repo.staged()
        self.assertEqual(result.returncode, 1)
        self.assertIn("R2", result.stderr)
        self.assertIn("사라졌습니다", result.stderr)

    def test_duplicate_definition_blocks(self) -> None:
        self.repo.write("notes.md", "- [R1] 복사한 첫 규칙.\n")
        result = self.repo.staged()
        self.assertEqual(result.returncode, 1)
        self.assertIn("여러 곳", result.stderr)

    def test_gap_blocks(self) -> None:
        self.repo.write("governance/rules.md", registry("| R1 | CLAUDE.md | 유효 | 하나 |", "| R3 | CLAUDE.md | 유효 | 셋 |"))
        self.repo.write("CLAUDE.md", "- [R1] 첫 규칙.\n- [R3] 셋째 규칙.\n")
        result = self.repo.staged()
        self.assertEqual(result.returncode, 1)
        self.assertIn("끊겼습니다", result.stderr)

    def test_unregistered_number_blocks(self) -> None:
        self.repo.write("docs.md", "이 일은 [R9] 를 따른다.\n")
        result = self.repo.staged()
        self.assertEqual(result.returncode, 1)
        self.assertIn("등록부에 없는 R9", result.stderr)

    def test_retired_reuse_blocks(self) -> None:
        self.repo.write("governance/rules.md", registry("| R1 | CLAUDE.md | 유효 | 하나 |", "| R2 | CLAUDE.md | 폐지 | 둘 |"))
        self.repo.write("governance/rules-retired.md", RETIRED_HEAD + "| R2 | 합쳤다 | 2026-12-21 |\n")
        result = self.repo.staged()
        self.assertEqual(result.returncode, 1)
        self.assertIn("폐지한 R2", result.stderr)
        self.repo.write("CLAUDE.md", "- [R1] 첫 규칙.\n")
        self.assertEqual(self.repo.staged().returncode, 0)

    def test_retired_without_record_blocks(self) -> None:
        self.repo.write("governance/rules.md", registry("| R1 | CLAUDE.md | 유효 | 하나 |", "| R2 | CLAUDE.md | 폐지 | 둘 |"))
        self.repo.write("CLAUDE.md", "- [R1] 첫 규칙.\n")
        result = self.repo.staged()
        self.assertEqual(result.returncode, 1)
        self.assertIn("사유와 날짜", result.stderr)

    def test_text_change_is_shown_not_blocked(self) -> None:
        self.repo.write("CLAUDE.md", "# 규칙\n\n- [R1] 첫 규칙을 고쳤다.\n- [R2] 둘째 규칙. [R1] 을 따른다.\n")
        result = self.repo.staged()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("전: 첫 규칙.", result.stdout)
        self.assertIn("후: 첫 규칙을 고쳤다.", result.stdout)

    def test_criteria_with_results_warns(self) -> None:
        self.repo.write("governance/criteria.md", "## EC1 기준\n- 기준: 바꿈\n")
        self.repo.write("docs/paper/draft.md", "수치 0.9\n")
        result = self.repo.staged()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("판정 기준", result.stdout)
        self.assertIn("docs/paper/draft.md", result.stdout)

    def test_raw_result_append_only(self) -> None:
        self.repo.write("code/experiment/results/ledger.jsonl", '{"a": 1}\n')
        self.repo.commit("result")
        self.repo.write("code/experiment/results/ledger.jsonl", '{"a": 1}\n{"a": 2}\n')
        self.assertEqual(self.repo.staged().returncode, 0)
        self.repo.write("code/experiment/results/ledger.jsonl", '{"a": 9}\n')
        result = self.repo.staged()
        self.assertEqual(result.returncode, 1)
        self.assertIn("덮어썼습니다", result.stderr)
        os.remove(self.repo.root / "code/experiment/results/ledger.jsonl")
        result = self.repo.staged()
        self.assertEqual(result.returncode, 1)
        self.assertIn("지웠습니다", result.stderr)

    def test_range_catches_skipped_hook(self) -> None:
        self.repo.write("CLAUDE.md", "- [R1] 첫 규칙.\n")
        head = self.repo.commit("--no-verify 로 올린 커밋")
        result = self.repo.check("range", self.base, head)
        self.assertEqual(result.returncode, 1)
        self.assertIn("R2", result.stderr)

    def test_entries_parse(self) -> None:
        sys.path.insert(0, str(HERE))
        import governance as gv

        entries = gv.parse_entries("# 제목\n\n## H5a 장애 없는 개입\n- 위상: 측정\n- 지탱: C-a\n\n본문은 무시\n- 키: 무시\n")
        self.assertEqual([e.id for e in entries], ["H5a"])
        self.assertEqual(entries[0].fields, {"위상": "측정", "지탱": "C-a"})


if __name__ == "__main__":
    unittest.main()

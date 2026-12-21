"""저장소의 git hook 을 켠다: ``git config core.hooksPath .githooks``.

clone 한 뒤 한 번 돌린다. 연구 플랫폼(research-agent)은 작업 폴더를 열 때 이 설정을 확인하고 켠다.

    python3 tools/governance/installHooks.py
"""

from __future__ import annotations

import os
import pathlib
import stat
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
HOOKS = ROOT / ".githooks"


def main() -> int:
    for hook in HOOKS.iterdir():
        if hook.is_file():
            mode = hook.stat().st_mode
            os.chmod(hook, mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    subprocess.run(["git", "-C", str(ROOT), "config", "core.hooksPath", ".githooks"], check=True)
    print("git hook 을 켰습니다: core.hooksPath = .githooks (pre-commit, pre-merge-commit, pre-push)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

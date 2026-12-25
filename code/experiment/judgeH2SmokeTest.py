"""EC-H2 판정 규칙 검증 — 답을 아는 합성 값에서 기준대로 갈리는가. 실측 데이터는 쓰지 않는다."""

from __future__ import annotations

import math
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import groundTruth  # noqa: E402
import judgeH2 as h2  # noqa: E402
from policyEngine import HOLD  # noqa: E402

RANDOM = np.random.default_rng(7)


def group(mean: float, spread: float = 0.01, repeats: int = 10) -> list[float]:
    """평균이 정확히 `mean` 인 셀 값들."""
    noise = RANDOM.normal(0, spread, repeats)
    return list(mean + noise - noise.mean())


def run(a5, a6, a7, goodput=(100, 100, 100), **shape) -> dict:
    """정책마다 `(s1 비용, s3 비용)`."""
    policies = ("A5", "A6", "A7")
    costs = {p: dict(zip(h2.SCENARIOS, (group(v, **shape) for v in pair)))
             for p, pair in zip(policies, (a5, a6, a7))}
    goodputs = {p: {s: group(g, 0.1) for s in h2.SCENARIOS} for p, g in zip(policies, goodput)}
    return h2.judge(costs, goodputs)


def verdicts(result: dict) -> tuple:
    return result["verdict"], *(result["comparisons"][b]["verdict"] for b in h2.BASELINES)


def main() -> int:
    yes, no, unseen = h2.SUPPORTED, h2.REFUTED, h2.NOT_SHOWN
    profiles = h2.serviceProfiles()
    cost = lambda action, truth: h2.decisionCost(action, truth, profiles)  # noqa: E731
    checks = [
        ("둘 다 이기면 지지", verdicts(run((.4, .4), (.5, .5), (.5, .5))), (yes, yes, yes)),
        ("하나만 이기면 부분 지지", verdicts(run((.4, .4), (.5, .5), (.4, .4))), ("부분 지지", yes, unseen)),
        ("한쪽에 지면 반박", verdicts(run((.4, .4), (.5, .5), (.3, .3))), (no, yes, no)),
        ("문턱 5% 에 못 미치면 보이지 못함",
         verdicts(run((.485, .485), (.5, .5), (.5, .5), spread=.001)), (unseen, unseen, unseen)),
        ("goodput 이 5% 넘게 낮으면 지지하지 않음",
         verdicts(run((.4, .4), (.5, .5), (.5, .5), goodput=(94, 100, 98))), ("부분 지지", unseen, yes)),
        # S1 에서 크게 이기고 S3 에서 조금 져도 같은 무게로 합쳐 판정한다
        ("S1, S3 을 같은 무게로 합침", verdicts(run((.4, .42), (.6, .4), (.6, .4))), (yes, yes, yes)),
        ("산포가 크면 보이지 못함", verdicts(run((.4, .4), (.44, .44), (.44, .44), spread=.3))[0], unseen),
        ("반복 9회면 미확정", run((.4, .4), (.5, .5), (.5, .5), repeats=9)["verdict"], "미확정"),
        ("중간 구간 9% 면 판정하지 않음",
         h2.applyMiddleShare({"verdict": yes}, .09)["verdict"], "판정하지 않음"),
        ("중간 구간 20% 면 한정", "caveat" in h2.applyMiddleShare({"verdict": yes}, .2), True),
        ("무조치 셀이 모두 느려지면 판정", h2.injectionProblem({s: [False] * 10 for s in h2.SCENARIOS}), None),
        ("무조치 셀 하나라도 느려지지 않으면 멈춤",
         h2.injectionProblem({"s1": [False] * 10, "s3": [False] * 9 + [True]}) is None, False),
        ("무조치 셀 9회면 멈춤",
         h2.injectionProblem({"s1": [False] * 9, "s3": [False] * 10}) is None, False),
        ("비용: 보류", (cost(HOLD, groundTruth.NORMAL), cost(HOLD, "S1")), (0.0, 1.0)),
        ("비용: 정상에 벌크헤드", math.isclose(cost("BULKHEAD", groundTruth.NORMAL), .0716), True),
        ("비용: S1 에 벌크헤드", math.isclose(cost("BULKHEAD", "S1"), .916), True),
        ("비용: S1 에 CB 는 무조치보다 비쌈", cost("CIRCUIT_BREAKER", "S1") > cost(HOLD, "S1"), True),
    ]
    # Holm: 작은 p 는 97.5%, 다음은 95% 구간으로 본다
    levels = sorted(c["intervalLevel"] for c in run((.4, .4), (.5, .5), (.45, .45))["comparisons"].values())
    checks.append(("Holm 보정 수준", levels, [.95, .975]))
    failures = 0
    for name, actual, expected in checks:
        passed = actual == expected
        failures += not passed
        print(f"{'PASS' if passed else 'FAIL'}  {name}" + ("" if passed else f": {actual} != {expected}"))
    print(f"\n{len(checks) - failures}/{len(checks)} 통과")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

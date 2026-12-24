"""비교군 A7 의 **공통 임계값**을 정한다 — 판정에 쓰지 않는 셀에서만.

왜 필요한가
===========

좁힌 H2 는 *"조치마다 다른 기준(`θₐ`)이 낫다"* 를 포함한다([[research/challenges.md]]
J40). 그것을 보이려면 모든 조치에 **같은 기준 하나**를 쓰는 정책과 비교해야 하는데,
그 값을 아무렇게나 고르면 비교군이 약해서 이긴 것인지 구분되지 않는다. 그래서 A7 에는
**공통 임계값 가운데 비용이 가장 낮은 값**을 준다(EC-H2, J41).

어떻게 정하는가
===============

보정용 A5 셀의 결정 로그에 노드 단위 정답 라벨을 붙이고([groundTruth.py](groundTruth.py)),
임계값마다 A7 이 냈을 결정의 실현 비용을 센다. 비용의 정의는
[kappaSensitivity.py](kappaSensitivity.py) `realisedCost` 와 같다.

    정상 (p=0)   개입 → `Dₐ·Rₐ`          보류 → 0
    장애 (p=1)   개입 → `(1−mₐ)L + Dₐ`   보류 → `L`

결정 비용을 셀 안에서 평균하고, 셀을 시나리오 안에서 평균한 뒤, 시나리오를 같은 무게로
평균한다. 가장 낮은 값을 고르고 같으면 작은 값을 쓴다.

🔴 **원장을 반드시 지정한다.** 판정용 셀이 들어가면 비교군을 판정 데이터에 맞춘 것이 된다.

⚠️ 궤적을 고정한 결정 수준의 반사실이다. 임계값을 바꾸면 실제로는 다음 틱의 위험도가
달라지므로 폐루프의 최적과 다를 수 있다.
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import pathlib
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "model"))

import comparePolicies as cmp  # noqa: E402
import groundTruth  # noqa: E402
import kappaSensitivity  # noqa: E402
from policyEngine import HOLD, PolicyEngine, defaultProfiles  # noqa: E402

CALIBRATION_POLICY = "A5"
AVAILABILITY_LOSS = 1.0
GRID = [step / 1000 for step in range(1, 1000)]


def costPairs(decisions: list[dict], predictionLeadSeconds: float) -> list[tuple]:
    """결정마다 `(p_eff, 개입 비용, 보류 비용)`. 임계값과 무관한 부분을 한 번만 계산한다."""
    # 문턱이 0 이면 A7 이 개입할 때 고를 조치가 그대로 나온다.
    engine = PolicyEngine(defaultProfiles(), AVAILABILITY_LOSS, kappa=1.0, commonThreshold=0.0)
    profiles = {p.name: p for p in defaultProfiles() if p.nodeType == "service"}
    pairs = []
    for entry in decisions:
        if entry["truth"] is None:
            continue   # 라벨 접합 실패 — 추측하지 않는다
        decision = engine.decide(entry["node"], "service", entry["bottleneck"],
                                 entry["meanRisk"], entry["uncertainty"], predictionLeadSeconds)
        if not math.isclose(decision.effectiveRisk, entry["effectiveRisk"], abs_tol=1e-9):
            raise ValueError("로그의 p_eff 가 κ=1 로 재현되지 않는다 — A5 기본 설정의 셀이 아니다")
        normal = entry["truth"] == groundTruth.NORMAL
        holdCost = 0.0 if normal else AVAILABILITY_LOSS
        if decision.action == HOLD:
            actCost = holdCost
        else:
            profile = profiles[decision.action]
            actCost = (profile.disruption * profile.reversibility if normal else
                       (1.0 - profile.mitigation(entry["bottleneck"])) * AVAILABILITY_LOSS
                       + profile.disruption)
        pairs.append((decision.effectiveRisk, actCost, holdCost))
    return pairs


def meanCost(pairs: list[tuple], threshold: float) -> float:
    return statistics.fmean(act if risk > threshold else hold for risk, act, hold in pairs)


def calibrate(pairsByScenario: dict[str, list[list[tuple]]]) -> tuple[float, dict[float, float]]:
    """`{시나리오: [셀의 결정들]}` 에서 비용이 가장 낮은 공통 임계값과 전체 곡선."""
    curve = {threshold: statistics.fmean(
        statistics.fmean(meanCost(pairs, threshold) for pairs in cells)
        for cells in pairsByScenario.values()) for threshold in GRID}
    return min(GRID, key=lambda threshold: (curve[threshold], threshold)), curve


def main() -> int:
    parser = argparse.ArgumentParser(description="A7 의 공통 임계값을 보정용 셀에서 정한다")
    parser.add_argument("--ledger", required=True, help="보정용 원장. 판정용 셀이 들어 있으면 안 된다")
    parser.add_argument("--scenarios", default="s1,s3")
    parser.add_argument("--minRepeats", type=int, default=3, help="시나리오마다 필요한 셀 수")
    parser.add_argument("--horizonSeconds", type=float, default=30.0)
    parser.add_argument("--output", required=True, help="결과 JSON (새 파일)")
    arguments = parser.parse_args()

    output = pathlib.Path(arguments.output)
    if output.exists():
        print(f"이미 있는 파일은 덮어쓰지 않는다: {output}")
        return 1

    scenarios = [s.strip() for s in arguments.scenarios.split(",") if s.strip()]
    cells = [c for c in kappaSensitivity.ownedCells(pathlib.Path(arguments.ledger))
             if c["policy"] == CALIBRATION_POLICY and c["scenario"] in scenarios]
    # 시나리오만 다르고 부하와 엔진 지문은 같아야 한 값으로 묶을 수 있다.
    cohorts = {cmp.cohortOf(c)[1:] for c in cells}
    if len(cohorts) > 1:
        print(f"부하나 엔진 지문이 다른 셀이 섞였다: {sorted(cohorts, key=str)}")
        return 1

    pairsByScenario: dict[str, list[list[tuple]]] = collections.defaultdict(list)
    used = []
    for cell in cells:
        pairs = costPairs(groundTruth.annotate(cell, groundTruth.labelingArguments()),
                          arguments.horizonSeconds)
        if pairs:
            pairsByScenario[cell["scenario"]].append(pairs)
            used.append(cell["decisionPath"])
    for scenario in scenarios:
        count = len(pairsByScenario.get(scenario, []))
        if count < arguments.minRepeats:
            print(f"{scenario}: 쓸 수 있는 A5 셀이 {count}개뿐이다 (필요 {arguments.minRepeats})")
            return 1

    chosen, curve = calibrate(pairsByScenario)
    print(f"셀 {len(used)}개 → 공통 임계값 {chosen:g} (비용 {curve[chosen]:.5f})")
    output.write_text(json.dumps({
        "commonThreshold": chosen, "cost": curve[chosen],
        "cohort": [str(v) for v in next(iter(cohorts))], "scenarios": scenarios,
        "decisionPaths": sorted(used),
        "curve": [[threshold, cost] for threshold, cost in curve.items()],
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"저장: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

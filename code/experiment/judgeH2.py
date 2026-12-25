"""EC-H2 판정 — A5 가 신뢰도 무시(A6)와 공통 임계값(A7)을 이기는가.

기준은 [governance/criteria.md](../../governance/criteria.md) EC-H2 와 EC0-S 이고 여기서는
**계산만 한다.** 문턱을 인자로 받지 않는다 — 결과를 보고 바꿀 수 없어야 한다([R3]).

무엇을 재는가
=============

셀의 비용은 결정마다의 실현 비용을 평균한 값이다(§2-B 에 `p=0`, `p=1` 을 대입).

    정상 (p=0)   개입 → `Dₐ·Rₐ`          보류 → 0
    장애 (p=1)   개입 → `(1−mₐ)L + Dₐ`   보류 → `L`

장애인지와 어떤 병목인지는 노드 단위 정답 라벨([groundTruth.py](groundTruth.py))에서 온다.
`mₐ` 도 **실제 병목**의 값을 쓴다 — 예측한 병목의 값을 쓰면 S1 에 CB 를 건 오선택이 잘 듣는
조치로 계산된다.

S1 과 S3 은 같은 무게로 합쳐 한 번 판정한다(J42). 셀을 시나리오 안에서 평균하고 두 시나리오를
평균한다. 시나리오별 값은 기술로만 낸다.

장애를 넣었는데 느려지지 않은 셀도 빼지 않는다 — 조치가 잘 들은 셀이 빠져 비교가 치우친다. 주입이
제대로 됐는지는 무조치(A4) 셀이 모두 느려졌는지로 본다(J43).

⚠️ `mₐ` 는 Scale-out 을 빼면 아직 가정값이다. 비용 판정은 그 값에 기댄다.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import statistics
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "model"))

import comparePolicies as cmp  # noqa: E402
import episodeValidity  # noqa: E402
import groundTruth  # noqa: E402
import kappaSensitivity  # noqa: E402
from policyEngine import HOLD, ActionProfile, defaultProfiles  # noqa: E402

PROPOSED, BASELINES = "A5", ("A6", "A7")
NO_ACTION = "A4"
SCENARIOS = ("s1", "s3")
AVAILABILITY_LOSS = 1.0

# EC-H2, EC0-S 의 값이다. 바꾸려면 기준을 먼저 바꾼다(인범 승인).
MIN_REPEATS = 10
BOOTSTRAP_SAMPLES = 10_000
FAMILY_ALPHA = 0.05
COST_MARGIN = 0.05
GOODPUT_MARGIN = 0.05
MIDDLE_FULL, MIDDLE_THIN = 0.25, 0.10

SUPPORTED, REFUTED, NOT_SHOWN = "지지", "반박", "보이지 못함"


def serviceProfiles() -> dict[str, ActionProfile]:
    return {p.name: p for p in defaultProfiles() if p.nodeType == "service"}


def decisionCost(action: str, truth: str, profiles: dict[str, ActionProfile]) -> float:
    """결정 하나의 실현 비용. `truth` 는 정상이거나 실제 병목 유형이다."""
    normal = truth == groundTruth.NORMAL
    if action == HOLD:
        return 0.0 if normal else AVAILABILITY_LOSS
    profile = profiles[action]
    if normal:
        return profile.disruption * profile.reversibility
    return (1.0 - profile.mitigation(truth)) * AVAILABILITY_LOSS + profile.disruption


def cellCost(rows: list[dict], profiles: dict[str, ActionProfile]) -> float | None:
    """셀의 결정당 평균 비용. 라벨을 붙이지 못한 결정은 뺀다."""
    costs = [decisionCost(r["action"], r["truth"], profiles) for r in rows if r["truth"] is not None]
    return statistics.fmean(costs) if costs else None


def pooledMean(byScenario: dict[str, list[float]]) -> float:
    return statistics.fmean(statistics.fmean(byScenario[s]) for s in SCENARIOS)


def bootstrapMeans(byScenario: dict[str, list[float]], random: np.random.Generator) -> np.ndarray:
    """셀(반복)을 시나리오 안에서 다시 뽑아 같은 무게로 합친 평균."""
    means = []
    for scenario in SCENARIOS:
        values = np.asarray(byScenario[scenario])
        picks = random.integers(0, len(values), size=(BOOTSTRAP_SAMPLES, len(values)))
        means.append(values[picks].mean(axis=1))
    return np.mean(means, axis=0)


def judge(costs: dict[str, dict[str, list[float]]], goodputs: dict[str, dict[str, list[float]]],
          seed: int = 0) -> dict:
    """`{정책: {시나리오: [셀 값]}}` 두 벌에서 EC-H2 를 판정한다."""
    short = [f"{policy} {scenario} {len(costs[policy][scenario])}회"
             for policy in (PROPOSED, *BASELINES) for scenario in SCENARIOS
             if len(costs[policy][scenario]) < MIN_REPEATS]
    if short:
        return {"verdict": "미확정", "reason": f"반복이 {MIN_REPEATS}회에 못 미친다: {', '.join(short)}",
                "comparisons": {}}

    random = np.random.default_rng(seed)
    proposedCost = pooledMean(costs[PROPOSED])
    proposedGoodput = pooledMean(goodputs[PROPOSED])
    proposedSamples = bootstrapMeans(costs[PROPOSED], random)
    samples = {b: bootstrapMeans(costs[b], random) - proposedSamples for b in BASELINES}
    pValues = {b: min(1.0, 2 * (1 + min(int((d <= 0).sum()), int((d >= 0).sum())))
                      / (BOOTSTRAP_SAMPLES + 1)) for b, d in samples.items()}

    comparisons, stopped = {}, False
    # Holm: 작은 p 부터 α/2, α 로 보고, 하나가 유의하지 않으면 그 뒤도 유의하지 않다.
    for rank, baseline in enumerate(sorted(BASELINES, key=lambda b: pValues[b])):
        alpha = FAMILY_ALPHA / (len(BASELINES) - rank)
        low, high = np.quantile(samples[baseline], [alpha / 2, 1 - alpha / 2])
        stopped = stopped or low <= 0 <= high
        cost, goodput = pooledMean(costs[baseline]), pooledMean(goodputs[baseline])
        saving = (cost - proposedCost) / cost if cost else 0.0
        goodputChange = (proposedGoodput - goodput) / goodput
        if stopped:
            verdict, reason = NOT_SHOWN, "신뢰구간이 0 을 포함한다(Holm 보정)"
        elif high < 0:
            verdict, reason = REFUTED, f"{baseline} 의 비용이 유의하게 낮다"
        elif saving < COST_MARGIN:
            verdict, reason = NOT_SHOWN, f"비용 차이 {saving:.1%} 가 문턱 {COST_MARGIN:.0%} 에 못 미친다"
        elif goodputChange < -GOODPUT_MARGIN:
            verdict, reason = NOT_SHOWN, f"goodput 이 {-goodputChange:.1%} 낮아 비열등 한계를 넘는다"
        else:
            verdict, reason = SUPPORTED, f"비용이 {saving:.1%} 낮다"
        comparisons[baseline] = {
            "verdict": verdict, "reason": reason, "cost": cost, "costDifference": cost - proposedCost,
            "interval": [float(low), float(high)], "intervalLevel": 1 - alpha,
            "relativeSaving": saving, "goodput": goodput, "goodputChange": goodputChange}

    verdicts = [c["verdict"] for c in comparisons.values()]
    if REFUTED in verdicts:
        overall = REFUTED
    elif all(v == SUPPORTED for v in verdicts):
        overall = SUPPORTED
    elif SUPPORTED in verdicts:
        overall = "부분 지지"
    else:
        overall = NOT_SHOWN
    return {"verdict": overall, "proposedCost": proposedCost, "proposedGoodput": proposedGoodput,
            "comparisons": comparisons}


def applyMiddleShare(result: dict, middleShare: float) -> dict:
    """EC-H2 의 전제. 중간 구간이 얇으면 한정을 달고, 거의 없으면 판정하지 않는다."""
    if middleShare < MIDDLE_THIN:
        return {**result, "verdict": "판정하지 않음",
                "reason": f"중간 구간이 {middleShare:.1%} 로 {MIDDLE_THIN:.0%} 미만이다"}
    if middleShare < MIDDLE_FULL:
        return {**result, "caveat": f"구간이 얇다({middleShare:.1%})"}
    return result


def selectCells(ledger: pathlib.Path, calibration: dict) -> tuple[list[dict], str | None]:
    """판정에 쓸 셀과, 쓸 수 없으면 그 까닭."""
    cells = [c for c in kappaSensitivity.ownedCells(ledger)
             if c["policy"] in (NO_ACTION, PROPOSED, *BASELINES) and c["scenario"] in SCENARIOS]
    if not cells:
        return [], "판정할 셀이 없다"
    cohorts = {cmp.cohortOf(c)[1:] for c in cells}
    if len(cohorts) > 1:
        return [], f"부하나 엔진 지문이 다른 셀이 섞였다: {sorted(cohorts, key=str)}"
    if [str(v) for v in next(iter(cohorts))] != calibration["cohort"]:
        return [], f"보정 셀과 부하나 엔진 지문이 다르다: {calibration['cohort']}"
    overlap = {c["decisionPath"] for c in cells} & set(calibration["decisionPaths"])
    if overlap:
        return [], f"보정에 쓴 셀이 들어 있다: {sorted(overlap)[:3]}"
    used = {c.get("commonThreshold") for c in cells if c["policy"] == "A7"}
    if used and used != {calibration["commonThreshold"]}:
        return [], f"A7 의 공통 임계값이 보정한 값과 다르다: {sorted(used, key=str)}"
    return cells, None


def notSlowed(cell: dict) -> bool:
    """장애를 넣었는데 정상 구간보다 느려지지 않은 셀인가."""
    baseline, fault = episodeValidity.windowMedians(HERE, cell)
    return not fault > baseline * episodeValidity.INVALID_RATIO


def injectionProblem(noAction: dict[str, list[bool]]) -> str | None:
    """무조치 셀 `{시나리오: [느려지지 않았는가]}` 로 본 주입의 문제. 없으면 `None`."""
    for scenario in SCENARIOS:
        flags = noAction[scenario]
        if len(flags) < MIN_REPEATS:
            return f"{scenario} 의 무조치 셀이 {len(flags)}회로 {MIN_REPEATS}회에 못 미친다"
        if any(flags):
            return f"{scenario} 의 무조치 셀 {len(flags)}개 가운데 {sum(flags)}개가 느려지지 않았다"
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="EC-H2 판정")
    parser.add_argument("--ledger", required=True, help="판정용 원장")
    parser.add_argument("--calibration", required=True,
                        help="calibrateCommonThreshold.py 의 결과 JSON")
    parser.add_argument("--middleShare", type=float, required=True,
                        help="위험 확률이 0.1~0.9 인 표본의 비율(0~1). EC-H2 의 전제")
    parser.add_argument("--output", required=True, help="결과 JSON (새 파일)")
    arguments = parser.parse_args()
    output = pathlib.Path(arguments.output)
    if output.exists():
        print(f"이미 있는 파일은 덮어쓰지 않는다: {output}")
        return 1
    if not 0.0 <= arguments.middleShare <= 1.0:
        print(f"middleShare 는 0~1 이어야 한다: {arguments.middleShare}")
        return 1

    calibration = json.loads(pathlib.Path(arguments.calibration).read_text(encoding="utf-8"))
    cells, problem = selectCells(pathlib.Path(arguments.ledger), calibration)
    if problem:
        print(problem)
        return 1

    problem = injectionProblem({s: [notSlowed(c) for c in cells
                                    if c["policy"] == NO_ACTION and c["scenario"] == s]
                                for s in SCENARIOS})
    if problem:
        print(f"장애 주입을 확인할 수 없어 판정하지 않는다: {problem}")
        return 1
    cells = [c for c in cells if c["policy"] != NO_ACTION]
    unslowed = [c["cellKey"] for c in cells if notSlowed(c)]

    profiles = serviceProfiles()
    empty = lambda: {p: {s: [] for s in SCENARIOS} for p in (PROPOSED, *BASELINES)}  # noqa: E731
    costs, goodputs, unusable, saturated, failed = empty(), empty(), [], [], 0
    for cell in cells:
        rows = groundTruth.annotate(cell, groundTruth.labelingArguments())
        cost, goodput = cellCost(rows, profiles), (cell.get("entryLoad") or {}).get("goodputRps")
        if cost is None or goodput is None:
            unusable.append(cell["cellKey"])
            continue
        costs[cell["policy"]][cell["scenario"]].append(cost)
        goodputs[cell["policy"]][cell["scenario"]].append(goodput)
        failed += sum(str(r.get("outcome", "")).startswith(("failed", "skipped")) for r in rows)
        if (cell.get("hostLoad") or {}).get("saturatedShare"):
            saturated.append(cell["cellKey"])

    result = applyMiddleShare(judge(costs, goodputs), arguments.middleShare)
    print(f"EC-H2: {result['verdict']}"
          + "".join(f" ({result[k]})" for k in ("reason", "caveat") if k in result))
    for baseline, row in sorted(result["comparisons"].items()):
        low, high = row["interval"]
        print(f"  A5 대 {baseline}: {row['verdict']}. {row['reason']}. 비용 차이 "
              f"{row['costDifference']:+.4f} [{low:+.4f}, {high:+.4f}] ({row['intervalLevel']:.1%}), "
              f"goodput {row['goodputChange']:+.1%}")
    print("시나리오별(기술):")
    byScenario = {}
    for scenario in SCENARIOS:
        for policy in (PROPOSED, *BASELINES):
            values = costs[policy][scenario]
            if values:
                byScenario[f"{policy}|{scenario}"] = {
                    "cells": len(values), "cost": statistics.fmean(values),
                    "goodput": statistics.fmean(goodputs[policy][scenario])}
                print(f"  {scenario} {policy}: 셀 {len(values)}, 비용 {statistics.fmean(values):.4f}, "
                      f"goodput {statistics.fmean(goodputs[policy][scenario]):.1f}")
    if unslowed:
        print(f"느려지지 않은 셀 {len(unslowed)}개 (빼지 않음): {', '.join(unslowed)}")
    if saturated:
        print(f"⚠️ 호스트가 포화된 셀 {len(saturated)}개 (EC0-V1): {', '.join(saturated)}")
    if unusable:
        print(f"⚠️ 비용이나 goodput 이 없어 뺀 셀 {len(unusable)}개: {', '.join(unusable)}")
    if failed:
        print(f"⚠️ 실행되지 않은 조치 {failed}건 — 비용은 결정대로 셌다")
    output.write_text(json.dumps({
        **result, "middleShare": arguments.middleShare, "byScenario": byScenario,
        "commonThreshold": calibration["commonThreshold"], "saturatedCells": saturated,
        "unslowedCells": unslowed,
        "unusableCells": unusable, "failedActions": failed,
        "decisionPaths": sorted(c["decisionPath"] for c in cells),
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"저장: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""원고의 비교를 반복 단위 부트스트랩 95% 구간으로 다시 낸다 (EC0-S 의 방식).

EC0-S 가 정한 것은 반복 단위 재표집, 10,000회, 95% 구간이다. 정하지 않은 것은 이미 있는
[judgeH2.py](judgeH2.py) 의 방식을 따른다: 평균의 차이, 조건마다 따로 재표집, 백분위 구간,
시드 0. 상대 변화의 구간은 차이의 구간을 관측한 대조 평균으로 나눈다
([scaleOutEffect.py](scaleOutEffect.py) 의 `relativeEffect` 와 같다). 대조 평균까지 다시 뽑는
비율 방식은 `ratioInterval` 로 함께 남긴다.

⚠️ **판정이 아니라 기술이다.** EC0-S 는 게이트 ③ 이후 데이터에만 적용하고 반복 10회 미만은
판정하지 않는다. 쿠버네티스 비교는 모두 3~5회다. 반복이 이만큼 적으면 백분위 구간이 참 산포보다
좁게 나온다. 3회면 재표본 27가지 가운데 하나가 최솟값만으로 채워지므로 구간의 끝이 관측값의
끝에 가깝다.

비용은 계산하지 않는다. 불확실성 할인은 같은 결정 기록에서 센 보류 비율의 차이만 다룬다.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import comparePolicies as policies  # noqa: E402
from hpaEffect import metric  # noqa: E402
from judgeH2 import BOOTSTRAP_SAMPLES  # noqa: E402
from scaleOutEffect import CHAIN_DIR, RESULTS_DIR, cellId, cohortLabel  # noqa: E402

SEED = 0
LEVEL = 0.95
RAW = CHAIN_DIR / "results"
FIRST = ("k8s-remediation-20261122-195336.json",)
BUDGET = ("k8s-budget/k8s-remediation-20261122-225008.json",)
J32 = ("k8s-j32/k8s-remediation-20261123-000200.json", "k8s-j32/k8s-remediation-20261123-013017.json")
J33 = ("k8s-j33/k8s-remediation-20261123-075826.json", "k8s-j33/k8s-remediation-20261123-082302.json")

# 이름: (원시 셀 파일, 시나리오, 처치 (코호트, 조치), 대조 (코호트, 조치), 커밋된 집계, 집계의 효과 이름)
COMPARISONS = {
    "증설, 장애 없음, 예산 30": (FIRST, "normal", ("base", "SCALE_OUT"), ("base", "NONE"),
                          "scaleOutEffect-20261122-195336.json", "base|normal"),
    "증설, 장애 없음, 예산 30, 재실행 1": (BUDGET, "normal", ("base", "SCALE_OUT"), ("base", "NONE"),
                                "scaleOutEffect-budget-20261122-225008.json", "base|normal"),
    "증설, 장애 없음, 예산 30, 재실행 2": (J32, "normal", ("base", "SCALE_OUT"), ("base", "NONE"),
                                "scaleOutEffect-j32-20261123-000200.json", "base|normal"),
    "증설, 장애 없음, 예산 70": (BUDGET, "normal", ("mc70", "SCALE_OUT"), ("mc70", "NONE"),
                          "scaleOutEffect-budget-20261122-225008.json", "mc70|normal"),
    "HPA, 장애 없음, 예산 30": (J32, "normal", ("hpa1", "NONE"), ("base", "NONE"),
                          "hpaEffect-j32-20261123-000200.json", "normal"),
    "HPA, 장애 없음, 예산 70": (J33, "normal", ("mc70-hpa1", "NONE"), ("mc70", "NONE"),
                          "hpaEffect-j33-20261123-075826.json", "normal"),
    "증설, S1, 예산 30": (FIRST, "s1", ("base", "SCALE_OUT"), ("base", "NONE"),
                      "scaleOutEffect-20261122-195336.json", "base|s1"),
    "증설, S3, 예산 30": (J33, "s3", ("base", "SCALE_OUT"), ("base", "NONE"),
                      "scaleOutEffect-j33-20261123-075826.json", "base|s3"),
    "HPA, S1, 예산 30": (J32, "s1", ("hpa1", "NONE"), ("base", "NONE"),
                      "hpaEffect-j32-20261123-000200.json", "s1"),
    "증설, S1, 예산 30, 요청 단위 분산": (J32, "s1", ("ka1", "SCALE_OUT"), ("ka1", "NONE"),
                                "scaleOutEffect-j32-20261123-000200.json", "ka1|s1"),
}
# 5.3절의 코호트(J29).
GATING = {"policy": "A5", "scenario": "s1", "workerCount": 32, "digest": "c299de2c4f92"}


def resampledMeans(values: list[float], random: np.random.Generator) -> np.ndarray:
    """반복을 다시 뽑은 평균. judgeH2.bootstrapMeans 의 시나리오 하나와 같다."""
    array = np.asarray(values)
    return array[random.integers(0, len(array), size=(BOOTSTRAP_SAMPLES, len(array)))].mean(axis=1)


def percentileInterval(samples: np.ndarray) -> list[float]:
    tail = (1 - LEVEL) / 2
    return [float(q) for q in np.quantile(samples, [tail, 1 - tail])]


def compare(treatment: list[float], control: list[float]) -> dict:
    random = np.random.default_rng(SEED)
    treated, controlled = resampledMeans(treatment, random), resampledMeans(control, random)
    base = float(np.mean(control))
    interval = percentileInterval((treated - controlled) / base)
    return {"relative": float(np.mean(treatment)) / base - 1.0, "interval": interval,
            "containsZero": interval[0] <= 0.0 <= interval[1],
            "ratioInterval": percentileInterval(treated / controlled - 1.0)}


def loadCells(names: tuple[str, ...]) -> list[dict]:
    return [c for name in names for c in json.loads((RAW / name).read_text(encoding="utf-8"))]


def clusterComparison(spec: tuple) -> dict:
    names, scenario, treatment, control, aggregateName, effectName = spec
    cells = loadCells(names)

    def pick(condition: tuple[str, str]) -> list[dict]:
        found = [c for c in cells if c["scenario"] == scenario
                 and (cohortLabel(c), c["remediation"]) == condition]
        return sorted(found, key=lambda c: c["repeat"])

    groups = {"treatment": pick(treatment), "control": pick(control)}
    values = {side: [metric(c) for c in group] for side, group in groups.items()}
    result = compare(values["treatment"], values["control"])

    # 원시 trace 에서 다시 낸 값이 커밋된 집계와 같아야 한다([R10]).
    aggregate = json.loads((RESULTS_DIR / aggregateName).read_text(encoding="utf-8"))
    committed = aggregate["effects"][effectName]
    if abs(committed["relative"] - result["relative"]) > 1e-9:
        raise ValueError(f"집계와 다르다: {aggregateName} {effectName}")
    saturated = {cellId(c): c["hostLoad"]["saturatedShare"] for group in groups.values() for c in group
                 if (c.get("hostLoad") or {}).get("saturatedShare")}
    return {**result, "values": values, "welchInterval": committed["relativeCi95"],
            "hostSaturatedShare": saturated, "source": f"{aggregateName} {effectName}"}


def gatingComparison() -> dict:
    """같은 결정 기록에 p̄ 와 p_eff 를 넣은 보류 비율의 실행별 차이. 실행을 다시 뽑는다."""
    wanted = (GATING["scenario"], GATING["workerCount"], GATING["digest"])
    cells = [c for c in policies.loadLedger(RESULTS_DIR / "ledger.jsonl")
             if policies.cohortOf(c) == wanted and c["policy"] in policies.GATED]
    thresholds = policies.observedThresholds(cells)
    selective = {b for b, ok in policies.gateableBottlenecks(cells, thresholds).items() if ok}
    runs = sorted((c for c in cells if c["policy"] == GATING["policy"]), key=lambda c: c["repeat"])
    holds = [policies.counterfactualHold(c, thresholds, only=selective) for c in runs]
    if None in holds:
        raise ValueError("벌크헤드 후보 결정이 없는 실행이 있다")
    deltas = [h["effectiveHold"] - h["meanHold"] for h in holds]
    samples = resampledMeans(deltas, np.random.default_rng(SEED))
    interval = percentileInterval(samples)
    return {"mean": float(np.mean(deltas)), "interval": interval,
            "containsZero": interval[0] <= 0.0 <= interval[1],
            "decisions": sum(h["decisions"] for h in holds), "values": deltas, "cohort": GATING}


def main() -> int:
    parser = argparse.ArgumentParser(description="원고 비교의 반복 단위 부트스트랩 구간")
    parser.add_argument("--output", required=True, help="결과 JSON (새 파일)")
    output = pathlib.Path(parser.parse_args().output)
    if output.exists():
        print(f"이미 있는 파일은 덮어쓰지 않는다: {output}")
        return 1

    report = {"method": {"unit": "반복", "samples": BOOTSTRAP_SAMPLES, "level": LEVEL, "seed": SEED,
                         "statistic": "평균의 차이 / 관측한 대조 평균", "interval": "백분위",
                         "pairing": "조건마다 따로 재표집. gating 만 같은 실행 안의 차이"},
              "comparisons": {name: clusterComparison(spec) for name, spec in COMPARISONS.items()},
              "gating": gatingComparison()}
    for name, row in report["comparisons"].items():
        low, high = row["interval"]
        oldLow, oldHigh = row["welchInterval"]
        print(f"{name}: {row['relative']:+.2%} [{low:+.2%}, {high:+.2%}]"
              f"  Welch [{oldLow:+.2%}, {oldHigh:+.2%}]  포화 {row['hostSaturatedShare'] or '없음'}")
    gating = report["gating"]
    print(f"보류 증가: {gating['mean'] * 100:+.2f}%p [{gating['interval'][0] * 100:+.2f},"
          f" {gating['interval'][1] * 100:+.2f}]  결정 {gating['decisions']}건")
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"기록: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

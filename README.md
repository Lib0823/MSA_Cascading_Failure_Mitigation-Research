# 신뢰도 기반 이질적 조치 선택을 통한 MSA 연쇄 장애 선제 대응 아키텍처

> **상태 (2026-11-25)**: 2학기. 3단 사슬 축소판(Docker Compose·맥북 minikube)으로 실험을 진행해
> **2027 춘계 학회 원고 초안을 완료**했다([draft](docs/paper/draft-spring2027.md), 투고 2027-03 무렵).
> 서비스 6~7개·LLM 노드·실험 머신을 쓰는 전체 실험은 학위논문 단계다. 현재 위치와 다음 할 일은
> [research/timeline.md](research/timeline.md) 맨 위에 있다.
> **2026-09-24 범위 재설계**: GNN이 주력 예측기에서 **검증 대상(비교군)** 으로 내려가고, 기여 서술이 "3축 나열"에서 **"선제 맥락의 조치 선택"이라는 결합**으로 바뀌었다. 경위는 [docs/feedback/0923_scope_redesign_proposal.md](docs/feedback/0923_scope_redesign_proposal.md).

## Abstract

모놀리식에서 쿠버네티스(K8s) 기반 분산 아키텍처로 전환하는 과정에서 마이크로서비스(MSA) 간 연쇄 장애(cascading failure) 위험이 급증한다. 기존 K8s HPA는 (1) 사후반응적이고, (2) 상태성 리소스 병목에서 Thundering Herd를 유발하며, (3) 서비스 간 위상 정보를 반영하지 못하고, (4) **스케일아웃이 물리적으로 불가능한 노드**(LLM 추론)에는 처방 자체가 성립하지 않는다.

본 연구의 주장은 이것이다 — **연쇄 장애는 자원 증설만으로 대응할 수 없으며, 선제 대응 특유의 두 제약 하에서 신뢰도에 따라 이질적 조치를 선택하는 정책이 신뢰도를 무시하고 고르는 정책보다 우월하다.**

선제 대응과 신뢰도 기반 조치 선택은 각각 단독으로는 선행연구가 다룬다(전자는 GRAF·DeepScaler·AGQ가 **단일 조치**로, 후자는 Safe Remediation이 **사후 복구**로). 둘의 결합도 조치가 레플리카 수 조절 **한 종류**일 때는 SLO-Scaler(2026)가 먼저 다뤘다. 본 연구는 **성격이 다른 여러 조치에 조치마다 다른 신뢰도 기준**을 두는 경우를 다룬다. 선제 대응과 조치 선택을 **결합하면 사후 복구에는 없는 두 제약이 생긴다**:

- **(a) 장애 미발생 시 개입 비용** — 사후에는 장애가 실재하므로 *"장애가 없는데 개입"* 이라는 경우 자체가 없다. 선제에서는 예측이 빗나가면 멀쩡한 시스템에 조치를 가한 순손실이 남는다. (원인은 예측 불확실성이 진단 불확실성보다 크다는 것이다)
- **(b) 조치 리드타임 제약** — `ℓₐ ≥ L_pred` 인 조치는 후보에서 자동 배제된다. 사후에도 실행시간은 걸리지만 *"늦어서 그 조치를 못 쓴다"* 는 **선택 제약으로 작동하지 않는다.**

본 연구는 이 두 제약 하에서 조치별 임계값 `θₐ`를 유도하는 Policy Engine을 제안하고, **두 제약을 모두 실측**해 그 필요성을 실증한다.

## Motivation

- 모놀리식 → K8s 분산 전환 시 연쇄 장애 위험 급증
- **자원 증설이 답이 아닌 두 가지 경우가 실재한다**:
  - **역효과** — 앱이 HPA로 스케일아웃되면 **총 DB 커넥션 요구 = 인스턴스 수 × 풀 크기** 가 늘어 DB `max_connections`를 초과한다
  - **불가능** — LLM 추론 노드는 GPU가 단일하면 레플리카를 늘릴 수 없다 (업계에서는 이미 품질 저하로 대응한다 — 본 연구는 이를 *새로운 발견*이 아니라 **주장의 두 번째 실증 사례**로 쓴다)
- 증상이 동형인데 정답 조치가 상충하는 구간이 존재하며(커넥션풀 고갈 ↔ 다운스트림 지연), 여기서 **틀린 조치는 무조치보다 나쁠 수 있다**

## Research Goal

선제 대응 특유의 제약(예측 불확실성 · 오탐 비용 · 조치 리드타임) 하에서 신뢰도에 따라 이질적 조치를 선택하는 Policy Engine을 설계하고 검증한다.

| 축 | GRAF | FIRM | DeepScaler | AGQ | **Safe Remediation** | 본 연구 |
|---|---|---|---|---|---|---|
| **개입 시점** | 선제 | 선제 | 선제 | 선제 | **사후** (RCA 진단 후) | **선제** |
| 예측 모델 | GNN(MPNN) | SVM | STGNN | STGNN+Q-learning | (RCA 외부화) | **①규칙/②GBM+위상feature/③GAT 비교** |
| 조치 공간 | 자원 할당 | 자원 재할당(전부 프로비저닝) | 자원 프로비저닝 | 자원 할당 | **런북형 복구 12종** | **질적 이질 4종** (CB/Bulkhead/Scale-out/Brownout) |
| 불확실성 활용 | 없음 | 없음 | 없음 | 없음 | **있음** (앙상블 M=5) | **있음** |
| **임계값 유도** | — | — | — | — | **조치 무관** (`𝝉(s)` 균일) | **조치별 `θₐ`** |
| **오탐 비용 / 리드타임 제약** | 미고려 | 미고려 | 미고려 | 미고려 | **정의상 부재** | **명시적 모델링** |

## Method

- **예측 레이어 — 위상 정보의 3단 사다리**: ① 규칙/임계값(위상 없음) → ② **GBM + 이웃 집계 feature**(주력) → ③ GAT(위상 학습, 검증 대상). ①→②가 *위상 정보 자체의 기여*를, ②→③이 *표현 학습의 기여*를 분리 측정한다. 출력은 병목 유형 다중 클래스 + 불확실성이며, **CPU만으로 학습·추론한다.**
- **의사결정 계층 (핵심 기여)**: 기대비용 최소화 비용함수. 신뢰도 구간을 손으로 긋지 않고 조치별 임계값 `θₐ = Dₐ·Rₐ / (mₐ·L − Dₐ(1−Rₐ))`가 유도된다. **완화효과 `mₐ`가 병목 유형에 의존**하므로 같은 조치가 시나리오마다 다른 값을 갖는다.
- **실행 계층 — 이질적 조치 4종**: Circuit Breaker(차단) / Bulkhead(동시성 제한) / Scale-out(자원 증설) / Brownout(품질 저하) + 무조치. Resilience4j로 애플리케이션 레이어에서 수행하므로 서비스 메시에 의존하지 않는다.
- **실험**: 지금까지는 자작 Spring 단일 이미지로 만든 `gateway → orders → payment → PostgreSQL` 사슬을 Docker Compose 와 맥북 minikube 에서 돌렸다. 부하는 직접 만든 폐루프 부하 생성기이고, 장애는 **앱 레벨에서 주입**한다. 학위논문 단계에서 6~7개 서비스(의존 깊이 4단) + LLM 노드(vLLM, 레플리카 1 고정)로 넓히고, 반응형 HPA·규칙 기반·단일 조치 정책·무조치와 비교한다. Online Boutique는 외부 타당성 보조 검증으로 둔다.

### 장애 시나리오

| # | 시나리오 | 정답 조치 | 검증 대상 |
|---|---|---|---|
| S1 | **DB 커넥션 고갈** (앱 HPA → 총 커넥션 요구가 DB `max_connections` 초과) | **Bulkhead** | 증설이 **역효과** |
| S2 | LLM 노드 포화 | **Brownout** | 증설이 **불가능** |
| S3 | 다운스트림 지연 | **Circuit Breaker** | **S1과의 증상 동형 쌍** |

S1과 S3는 관측 증상이 유사하지만 정답이 상충한다. 실측에서 S3에 Bulkhead를 걸면 p95가 4배(481 → 1,873ms)가 됐고, S1에 Circuit Breaker를 걸면 128 워커 장애 구간의 입구 오류율이 평균 76%였다. 이 쌍이 *"신뢰도에 따라 조치를 가른다"* 의 필요성을 실증한다.

자세한 설계 근거와 심사 방어 논리는 [docs/proposal.md](docs/proposal.md)를 참고.

## Results

2026-11-24 기준, 3단 사슬 축소판(단일 머신, Docker Compose·맥북 minikube)에서 나온 결과다. 상세는 원고
초안 [docs/paper/draft-spring2027.md](docs/paper/draft-spring2027.md) 와 [research/challenges.md](research/challenges.md) J29~J38.

- **조치별 임계값이 유도된다.** 실측한 즉시 비용 `Dₐ` 만으로 CB 는 θ = 0.00025(상시 장전), Bulkhead 는 0.46(선별 투입), Scale-out 은 θ = ∞(자동 배제)가 나온다.
- **증설의 득실은 DB 커넥션 예산이 정한다.** 장애가 없을 때 예산 30 에서 증설은 처리량을 −53.5%, CPU 기반 HPA 는 −25.1% 바꿨고, 예산 70 에서는 각각 +58.2%·+59.8% 였다. 장애 중 증설은 효과가 없었다(S1 +0.4%, S3 +0.3%).
- **불확실성 할인**은 벌크헤드 후보 결정의 보류를 평균 +8.8%p 늘렸다(17회, 95% 신뢰구간 +6.6~+10.9%p). 비용이 줄었는지는 확정되지 않았다(p = 0.57).
- **S1·S3 를 가르는 최소 관측은 풀 획득 대기(f2)와 지연(f4) 둘이다**(macro F1 0.937 ± 0.041). 표준 지표만 쓰면 0.647 ± 0.139 다. 이웃 집계는 3클래스 F1 을 0.736 → 0.887 로 올린다.
- **폐루프 정책 비교(S1)에서는 무조치의 goodput 이 가장 높았다**(196.0 rps, 제안 정책 185.7). 용량이 고정된 환경에서 호출자 측 조치는 대기 위치만 옮긴다.
- **결론 결정표** — 학습된 판정을 깊이 2 트리로 줄이면 조치 전 판정에서 GBM 과 같거나 나았다. 조치는 자기 진단 신호(풀 대기율)를 지운다 → [docs/decision-table.md](docs/decision-table.md).

산출물 목록은 [research/outputs.md](research/outputs.md)에 있다.

## Repository Structure

```text
.
├── README.md
├── CLAUDE.md                 # Claude Code 작업 규칙 (하네스 · 커밋 규칙)
│
├── governance/               # 연구 기준 문서 (Charter · Evidence · Scope · Criteria · 규칙 등록부 R · 에이전트 지침 · 실험 프로필)
├── .githooks/                # 규칙 무결성 hook (설치: python3 tools/governance/installHooks.py)
│
├── docs/
│   ├── proposal.md           # 연구계획서 (아키텍처 설계, 실험 설계, 심사 방어 전략, 참고문헌)
│   ├── paper/                # 2027 춘계 학회 원고 초안 · 골격 · 그림 · 분량 추정기
│   ├── decision-table.md     # 결론 결정표 초안 (관측 → 판정 → 조치)
│   └── feedback/             # 외부 · 자체 검토 기록
│
├── research/
│   ├── overview.md           # 연구 소개 요약
│   ├── timeline.md           # 현재 위치 · 다음 할 일 · 일정 · 리스크 관리
│   ├── environment.md        # 실험 환경 사양 · 제약 · 실험 프로토콜
│   ├── challenges.md         # 의사결정 및 팩트체크 로그 (J1~J38)
│   ├── outputs.md            # 산출물 현황
│   ├── seminar/              # 세미나 자료 (이미지)
│   └── study_notes/          # 연구를 위한 학습 커리큘럼 및 주제별 학습 노트
│
├── code/
│   ├── services/             # 자작 Spring 서비스 (단일 이미지 + 프로파일, Resilience4j 조치, 장애 주입)
│   ├── chain/                # 사슬 실행 · 역라벨링 하네스와 실행 결과
│   ├── calibration/          # 게이트 ①.5 캘리브레이션 · 폐루프 부하 생성기
│   ├── model/                # 예측기(규칙 · GBM) · Policy Engine · 분석 스크립트와 결과
│   ├── control/              # 폐루프 제어기 · 예측기 학습
│   ├── experiment/           # 배치 실행 · 정책 비교 · 조치별 측정과 결과 원장
│   ├── backend/ simulator/ utils/   # 초기 구조로 남은 빈 폴더
│   └── requirements.txt
│
├── deploy/k8s/               # K8s 매니페스트 (기본 · Compose 등가 · 로컬 접속)
├── ontology_temp/            # 도메인 온톨로지 원본 (OWL · 요약)
├── devkit/                   # 온톨로지 스캔 결과 · 뷰어
├── tools/                    # 문서 링크 검사기 · governance/ 규칙 검사기
├── data/                     # 초기 구조로 남은 빈 폴더 (raw · processed · sample)
└── assets/                   # 초기 구조로 남은 빈 폴더 (diagrams · figures · images)
```

> 실행 결과는 `code/chain/results`·`code/experiment/results`·`code/model/*.json` 에 있다. `code/backend`·`simulator`·`utils`, `data/`, `assets/` 는 초기 구조로 남겨 둔 빈 폴더다(`.gitkeep`). `LICENSE`는 아직 정하지 않았다.

## Related Links

- GRAF (KAIST INA Lab): https://ina.kaist.ac.kr/projects/graf/
- FIRM (USENIX OSDI 2020): https://www.usenix.org/conference/osdi20/presentation/qiu
- AGQ (Future Generation Computer Systems): https://www.sciencedirect.com/science/article/abs/pii/S0167739X25002043
- GraphGRU: https://library.sogang.ac.kr/eds/detail/edseee_edseee.10077915

전체 참고문헌 목록과 각 논문과의 관계는 [docs/proposal.md](docs/proposal.md#참고문헌-references)를 참고.

# Evidence Matrix — 하위 주장과 실험 증거

> 하위 주장([charter.md](charter.md))마다 그것을 지탱하거나 반박하는 증거를 한 항목으로 적는다. 수치의 서술 원본은
> 원고([docs/paper/draft-spring2027.md](../docs/paper/draft-spring2027.md))와 판단 기록
> ([research/challenges.md](../research/challenges.md))이고, 이 파일은 그 수치가 어느 결과 파일에서 왔는지를 잇는다.
>
> 필드
> - 주장: 지탱하는 하위 주장 ID(쉼표). 반박 증거도 적는다(방향 칸).
> - 방향: 지지 / 반박 / 부분 / 미확정
> - 종류: **실측**(결과 파일에서 계산한 값) / **설계값**(가정, 아직 실측이 아님) / **유도값**(실측을 식에 넣어 나온 값)
> - 파일: 근거 결과 파일(쉼표, `*` 허용). 훅이 있는지 확인한다.
> - 기록: 판단 기록 J 번호
> - 검증: 미검증 / 검증됨(<보고서 ID>) — 검증 에이전트가 재계산으로 확인했는지
>
> 원고에 들어가는 수치는 이 파일에 항목이 있어야 한다([R6]). 결과를 생성한 에이전트가 같은 항목의 검증자가 되지 않는다([R4]).

## E1 Scale-out 즉시 비용과 완화효과
- 주장: H4, H6
- 방향: 부분
- 종류: 실측
- 값: Dₐ(SCALE_OUT) = 0.535(5회, 부트스트랩 95% CI 0.473~0.597), mₐ(S1) ≈ 0, θ = ∞(자동 배제)
- 파일: code/experiment/results/scaleOutEffect-20261122-195336.json, code/experiment/scaleOutEffect.py, code/experiment/results/bootstrapIntervals.json
- 기록: J31, J34, J44
- 검증: 미검증

## E2 증설의 득실은 DB 커넥션 예산이 정한다
- 주장: H4
- 방향: 부분
- 종류: 실측
- 값: 장애 없음, 예산 30 에서 증설 −53.5%, CPU HPA −25.1% / 예산 70 에서 +58.2%, +59.8%. 장애 중 증설 S1 +0.4%, S3 +0.3%, HPA S1 +0.5%. 반복 3~5회의 부트스트랩 95% CI 는 결과 파일에 있고 판정에 쓰지 않는다
- 파일: code/experiment/results/scaleOutEffect-20261122-195336.json, code/experiment/results/scaleOutEffect-budget-20261122-225008.json, code/experiment/results/scaleOutEffect-j33-20261123-075826.json, code/experiment/results/hpaEffect-j32-20261123-000200.json, code/experiment/results/hpaEffect-j33-20261123-075826.json, code/chain/results/k8s-budget/remediation-ledger.jsonl, code/experiment/results/bootstrapIntervals.json
- 기록: J32, J33, J44
- 검증: 미검증

## E3 요청 단위 분산에서 S1 증설은 역효과
- 주장: H4
- 방향: 지지
- 종류: 실측
- 값: keep-alive 끔(요청마다 파드 선택) m_scale-out(S1) = −0.979
- 파일: code/experiment/results/scaleOutEffect-j32-20261123-000200.json, code/experiment/results/hpaEffect-j32-20261123-000200.json
- 기록: J32
- 검증: 미검증

## E4 조치별 임계값이 유도된다
- 주장: H2
- 방향: 지지
- 종류: 유도값
- 값: CB θ = 0.00025(상시 장전), Bulkhead θ = 0.46(선별 투입), Scale-out θ = ∞
- 파일: code/experiment/results/sensitivityTheta.json, code/model/policyEngine.py
- 기록: J19, J23, J34
- 검증: 미검증

## E5 불확실성 할인은 보류를 늘린다
- 주장: H2
- 방향: 지지
- 종류: 실측
- 값: 벌크헤드 후보 결정의 보류 +8.8%p(17회, 부트스트랩 95% CI +6.9~+10.8%p)
- 파일: code/experiment/results/decisions-A5-s1-r*.jsonl, code/experiment/results/policyComparison.json, code/experiment/results/bootstrapIntervals.json
- 기록: J29, J44
- 검증: 미검증

## E6 불확실성 할인의 비용 효과는 미확정
- 주장: H2
- 방향: 미확정
- 종류: 실측
- 값: κ=1 과 κ=0 의 비용 차이 p = 0.57(17회). 결과 파일의 비용 곡선은 κ=0 이 가장 비싸고 κ=15 가 가장 싸지만, 비용 효과는 확정되지 않았다(J29). J25 의 「비용 최소 κ=0」 은 J28 이 라벨 오류로 정정했다
- 파일: code/experiment/results/kappaSensitivity.json
- 기록: J25, J28, J29
- 검증: 미검증

## E7 폐루프 S1 에서 무조치가 가장 높은 goodput
- 주장: H2, H3
- 방향: 반박
- 종류: 실측
- 값: 무조치(A4) 196.0 rps, 제안 정책 185.7 rps. 용량 고정 환경에서 호출자 측 조치는 대기 위치만 옮긴다
- 파일: code/experiment/results/policyComparison.json, code/experiment/results/ledger.jsonl
- 기록: J21, J22
- 검증: 미검증

## E8 증상 동형 쌍에서 오선택은 무조치보다 나쁘다
- 주장: H5b
- 방향: 지지
- 종류: 실측
- 값: S3 에 Bulkhead p95 481 → 1,873ms, S1 에 CB 128 워커 장애 구간 입구 오류율 평균 76%
- 파일: code/chain/results/h5b-*.json, code/chain/compareRemediation.py
- 기록: proposal §4-6 (J 번호 없음)
- 검증: 미검증

## E9 장애 없는 구간의 개입
- 주장: H5a
- 방향: 부분
- 종류: 실측
- 값: GBM 은 장애 없는 정상 표본 4,821건 중 35.2% 에 개입(CB 장전 1,691건, 벌크헤드 4건, 표본당 비용 0.00013, Δ = 30초). 결정표는 0.0%
- 파일: code/model/deltaSweep.json, code/model/decisionTable.json
- 기록: J24, J26, J37
- 검증: 미검증

## E10 S1, S3 를 가르는 최소 관측은 f2 + f4
- 주장: H7, H5b
- 방향: 지지
- 종류: 실측
- 값: f2+f4 S1vsS3 macro F1 0.937 ± 0.041, 표준 지표만 0.647 ± 0.139, f2 기여 +0.284
- 파일: code/model/minimalObservation.py
- 기록: J36
- 검증: 미검증
- 비고: 결과 JSON 이 커밋돼 있지 않다. 재계산하려면 스크립트를 다시 돌려야 한다.

## E11 이웃 집계 feature 의 기여
- 주장: H1
- 방향: 지지
- 종류: 실측
- 값: 3클래스 F1 0.736 → 0.887(②-self→②)
- 파일: code/model/tierComparison.json, code/model/compareTiers.py
- 기록: J36
- 검증: 미검증

## E12 결론 결정표: 조치 전 판정은 특징 셋짜리 표가 GBM 보다 낫다
- 주장: H7
- 방향: 지지
- 종류: 실측
- 값: 자연 에피소드 3클래스 macro F1 결정표 0.859, GBM 0.833. 조치는 자기 진단 신호(풀 대기율)를 지운다
- 파일: code/model/decisionTable.json, code/model/decisionTable.py
- 기록: J37
- 검증: 미검증

## E13 병목 유형별 완화효과 가정
- 주장: H2, H3
- 방향: 미확정
- 종류: 설계값
- 값: mₐ 가 병목 유형에 의존한다는 가정(같은 조치가 S1 음수, S2 0, S3 높음). 실측에서 증설의 mₐ 는 S1, S3 모두 0 에 가까웠다
- 파일: code/model/policyEngine.py
- 기록: J31, J33
- 검증: 미검증

## E14 H3 이질성의 우위
- 주장: H3
- 방향: 미확정
- 종류: 설계값
- 값: 아직 증거 없음. 이 testbed 에서 Scale-out 이 이기는 장애가 없고 Brownout(S2)은 측정하지 못했다
- 파일:
- 기록: J33
- 검증: 미검증

# Scope Ledger — 범위 대장

> 새 작업을 시작하기 전에 그 작업이 어느 하위 주장([charter.md](charter.md))을 뒷받침하는지 여기서 확인한다 ([R1]).
>
> 분류
> - **본류**: 핵심 주장을 직접 뒷받침한다
> - **최소 처리**: 논문 성립에 필요한 보조 작업
> - **후속**: 현재 논문의 주장과 직접 관련이 없는 확장. 기록만 하고 사용자 승인 없이 본류로 옮기지 않는다 ([R7])
>
> 필드: 분류, 주장, 상태(진행 전 / 진행 중 / 완료 / 보류 / 기각), 출처. 에이전트는 **후속** 항목을 새로 더할 수 있다.
> 분류를 바꾸거나 본류, 최소 처리 항목을 새로 만드는 것은 범위 변경이라 인범 승인이 필요하다.

## SC1 S1↔S3 증상 동형 쌍의 통제 실험
- 분류: 본류
- 주장: H5b, H7, H2
- 상태: 진행 중
- 출처: docs/proposal.md §4-6

## SC2 Policy Engine 조치별 임계값 θₐ 유도
- 분류: 본류
- 주장: H2
- 상태: 진행 중
- 출처: docs/proposal.md §2-B

## SC3 장애 미발생 구간의 개입 비용 측정
- 분류: 본류
- 주장: H5a
- 상태: 진행 중
- 출처: docs/proposal.md §4-4

## SC4 조치 리드타임 ℓₐ 계측(조치 4종)
- 분류: 본류
- 주장: H6
- 상태: 진행 중
- 출처: docs/proposal.md §4-4, research/challenges.md J10

## SC5 Scale-out 역효과와 DB 예산 의존(K8s)
- 분류: 본류
- 주장: H4
- 상태: 완료
- 출처: research/challenges.md J30~J34

## SC6 S2 LLM 노드 포화(vLLM 실 서빙)와 Brownout
- 분류: 본류
- 주장: H4, H3
- 상태: 보류
- 출처: research/timeline.md 게이트 ③ (실험 머신 필요)

## SC7 용량 포화형 장애(Scale-out 이 이기는 장애)
- 분류: 본류
- 주장: H3
- 상태: 진행 전
- 출처: docs/proposal.md §2-B 2026-11-23 주석

## SC8 위상 정보 3단 사다리 ①→②
- 분류: 최소 처리
- 주장: H1
- 상태: 완료
- 출처: research/challenges.md J36

## SC9 예측기 ③ GAT
- 분류: 최소 처리
- 주장: H1
- 상태: 진행 전
- 출처: research/timeline.md (컷 2순위)

## SC10 Online Boutique 보조 검증
- 분류: 최소 처리
- 주장: H5b, H7
- 상태: 진행 전
- 출처: docs/proposal.md §4-3 C (컷 1순위)

## SC11 코퍼스 기록 공백 처리
- 분류: 최소 처리
- 주장: H7, H5a
- 상태: 진행 전
- 출처: research/timeline.md 작업 #6, research/challenges.md J38

## SC12 온톨로지 재점검
- 분류: 최소 처리
- 주장: 전체
- 상태: 진행 전
- 출처: research/timeline.md 작업 #5

## SC13 춘계 학회 원고(2027-03 투고)
- 분류: 최소 처리
- 주장: 전체
- 상태: 진행 중
- 출처: docs/paper/draft-spring2027.md

## SC14 조치 인지 예측기(J37 선택지 c)
- 분류: 후속
- 주장: H7
- 상태: 보류
- 출처: research/challenges.md J37, research/timeline.md (면담 뒤)

## SC15 수십~수백 서비스 규모의 확장성 검증
- 분류: 후속
- 주장: 없음
- 상태: 보류
- 출처: docs/proposal.md §5-4

## SC16 사후 복구 baseline(예측 대 진단 불확실성 비교)
- 분류: 후속
- 주장: C-a (설명으로만 쓴다)
- 상태: 보류
- 출처: docs/proposal.md §0-1

## SC17 LLM 진단기 비교축
- 분류: 후속
- 주장: 없음
- 상태: 기각
- 출처: research/challenges.md J11

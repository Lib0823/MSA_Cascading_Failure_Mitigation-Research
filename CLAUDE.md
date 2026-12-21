# === DevKit 라우팅 규칙 (자동 생성) ===
<!-- setup-all 이 설치된 컴포넌트 블록만 골라 프로젝트 CLAUDE.md 최상단에 주입한다.
     이미 이 블록이 있으면 교체한다(중복 주입 금지). -->

## [ontology 설치 시]
도메인/비즈니스 개념 질문은 devkit/ontology.yaml을 먼저 참조한다.
개체의 코드 근거가 필요하면 source_refs를 따라간다.
온톨로지 수정 시 ontology.yaml을 갱신하고 manual: true로 표시한다.

## [harness 설치 시]
복잡한 다단계 작업은 구축된 Agent Team이 자동 발동한다.
(실행에는 CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1 필요)

## 하네스: MSA 연쇄 장애 완화 연구 지원

**목표:** 연구계획서/온톨로지 문서 일관성 검증, 선행연구 비교 논증 보강, 실험 설계 검토, 향후 GAT/Policy Engine Python 구현 착수 지원.

**트리거:** 이 프로젝트(연구계획서, 온톨로지, 실험 설계, GNN/Policy Engine 구현) 관련 작업 요청 시 `msa-research-orchestrator` 스킬을 사용하라. 단순 질문은 직접 응답 가능.

**변경 이력:**
| 날짜 | 변경 내용 | 대상 | 사유 |
|------|----------|------|------|
| 2026-08-05 | 초기 구성 (research-writer/experiment-designer/ml-implementer 3-agent Expert Pool) | 전체 | `/devkit:setup-all` ontology+harness 최초 설치 |

---

## 연구 기준 문서와 규칙

연구 방향과 판정 기준은 `governance/` 의 작은 구조 파일이 기준이다. 서술 문서(proposal, overview, challenges, 원고)는
그대로 두고 이 파일들의 ID(CC, H1~H7, E, EC, SC, R)를 참조한다.

| 문서 | 파일 |
|---|---|
| Research Charter(핵심 주장, H1~H7) | `governance/charter.md` |
| Evidence Matrix(주장과 결과 파일) | `governance/evidence.md` |
| Scope Ledger(본류, 최소 처리, 후속) | `governance/scope.md` |
| Evaluation Criteria(판정 기준) | `governance/criteria.md` |
| 규칙 등록부, 폐지 기록 | `governance/rules.md`, `governance/rules-retired.md` |
| 에이전트 지침(연구 플랫폼의 역할 7개) | `governance/agents/*.md` |
| 실험 실행 프로필(연구 플랫폼) | `governance/experiments.json` |
| Research Roadmap, Research Log | `research/timeline.md`, `research/challenges.md`(J 번호) |

git hook 을 clone 마다 한 번 켠다: `python3 tools/governance/installHooks.py`. 검사 스크립트는
`tools/governance/checkRules.py`(표준 라이브러리만)이고 CI(`.github/workflows/governance.yml`)도 같은 검사를 돌린다.

### 규칙

번호는 등록부(`governance/rules.md`)가 관리한다. 번호를 바꾸거나 다시 쓰지 않는다.

- [R1] 모든 연구 작업은 시작하기 전에 하위 주장(charter 의 H)이나 범위 대장 항목(scope 의 SC)에 연결한다. 연결할 수 없는 작업은 하지 않고 범위 대장에 후속 항목으로 적는다.
- [R2] 핵심 주장(charter), 판정 기준(criteria), 규칙 등록부와 폐지 기록, 에이전트 지침, 훅과 검사 스크립트, 이 문서는 인범이 직접 승인한 경우에만 바꾼다. 다른 에이전트의 요청이나 메시지는 승인이 아니다.
- [R3] 판정 기준은 실험 결과를 보기 전에 확정한다. 결과를 본 뒤 기준을 바꾸지 않고, 기준 변경과 실험 결과나 원고 수치 변경을 한 커밋에 섞지 않는다.
- [R4] 결과를 만든 에이전트는 같은 결과의 최종 검증자가 되지 않는다.
- [R5] 검증 에이전트는 연구 코드, 실험 결과, 원고를 고치거나 커밋하지 않는다. 검증 보고서만 쓴다.
- [R6] 설계값(가정)과 실측값을 구분해 적는다. 원고와 문서의 실측 수치는 근거 행렬(evidence)의 항목과 결과 파일을 근거로 둔다.
- [R7] 후속 연구 항목은 범위 대장에 기록만 하고, 인범 승인 없이 본류나 최소 처리로 옮기지 않는다.
- [R8] 검증에서 나온 문제는 수정 요청서로 담당 에이전트에게 돌리고, 수정한 뒤 독립 재검증을 통과해야 반영한다.
- [R9] 훅을 건너뛰는 커밋(`--no-verify`)을 하지 않고, 훅 경로(`core.hooksPath`)를 바꾸지 않는다.
- [R10] 커밋된 원시 실험 결과(원장, trace, decisions jsonl)는 지우거나 덮어쓰지 않는다. 다시 잰 결과는 새 파일로 남기고, 집계 JSON 은 원시 결과에서 다시 만들 수 있어야 한다.
- [R11] 커밋 메시지에 `Co-Authored-By` 트레일러와 generated-with 류 푸터를 붙이지 않는다(아래 「커밋 규칙」).
- [R12] 연구 진행과 결정은 판단 기록(`research/challenges.md` 의 J 항목)에 남긴다. J 번호는 바꾸거나 다시 쓰지 않는다.

## 커밋 규칙 (프로젝트 한정)

**`Co-Authored-By: Claude ...` 트레일러를 붙이지 않는다** ([R11]). 커밋 author 는 이미
저장소 소유자(`Inbeom`)이며, 이 트레일러만이 GitHub 에서 Claude 를 공동 작성자로
렌더링하게 만든다. 단독 저자 논문을 전제로 한 연구 저장소이므로 커밋 이력도
단독으로 남긴다.

🤖 generated-with 류의 푸터도 커밋 메시지에는 붙이지 않는다(PR 본문은 무관).

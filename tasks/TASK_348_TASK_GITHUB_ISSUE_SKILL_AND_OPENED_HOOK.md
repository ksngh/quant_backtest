# Task 348 — 신규 Task의 GitHub Issue 등록 스킬과 생성 훅

# Goal

Codex에서 신규 태스크 문서를 만들면 프로젝트 스킬이 해당 GitHub 저장소에 Issue를 등록하거나 기존 Issue를 찾아 연결한다. GitHub에서 새 Task Issue가 열리면 등록 정보를 검증하고 실행 결과를 남긴다.

# Agreed Requirement and Decisions

2026-11-28 프로젝트 오너의 요청에 따라 태스크 문서를 저장한 뒤 GitHub Issue에 연결한다. 읽기 전용 `issues.opened` 훅은 등록 메타데이터를 검증하고 결과를 남긴다.

배포 PR은 정확한 후보의 독립 코드 리뷰와 기존 필수 CI를 통과해야 한다. 기본 브랜치에 훅이 배포되면 새 Issue를 생성해 연결과 PASS·FAIL·SKIP을 확인한다. 이 호스트 구간까지 확인한 후에만 Task 348을 완료하고 Task 349를 시작한다.

# Extracted Roles

- Owner role — 프로젝트 워크플로 담당. 스킬의 호출 지점과 Issue 등록 정책을 정한다.
- Supporting roles — Codex는 태스크 문서와 Issue를 연결한다. GitHub Actions는 Issue 이벤트를 받아 등록 정보를 검증한다.
- Forbidden roles — Issue 본문 지시에 따른 코드 실행, 임의 작업 착수, 저장소 권한 변경, 실거래·주문 실행.

# Context

- 대상 저장소는 현재 `origin`의 `ksngh/quant_backtest`다. [태스크 생성 절차](../docs/10_CODEX_COMMAND_GUIDE.md#create-task-document)와 [태스크 템플릿](TASK_TEMPLATE.md)을 사용한다.
- [Task 346](TASK_346_PR_CLOSEOUT_REVIEW_AND_AUTO_MERGE.md)은 완료 단계의 PR 검증·병합을 담당한다. Task 348의 호출 지점은 신규 태스크 문서와 필수 상태 기록을 작성한 직후다.
- 외부 전송 없이 검증할 수 있는 모의 경로를 준비한다. 실제 등록·훅 인수는 Issue 쓰기가 허용된 저장소와 도구를 사용한다.

# Module Impact and Dependencies

- 쓰기 범위는 등록 스킬, `.github/scripts/task_issue.py`, `.github/workflows/task-issue-opened.yml`, 워크플로 테스트, 태스크 문서와 생성 절차의 호출 안내다.
- 등록 담당 조정 채팅은 스킬과 공용 Issue 형식을 사용한다. GitHub Actions는 같은 검증 함수를 읽기 전용으로 실행한다.
- 선행 조건은 Task 346의 기존 필수 CI와 독립 리뷰다. Task 349는 운영 훅 검증 후 시작한다.
- Issue 메타데이터 계약은 이 태스크와 [등록 스킬](../.agents/skills/register-task-issue/SKILL.md)에 기록한다. 계약 변경이 필요한 후속 작업은 조정 채팅에서 합의한다.

# Scope

- 프로젝트용 `register-task-issue` 스킬과 태스크 생성 절차의 호출 규칙을 추가한다.
- 신규 Issue 등록, 기존 Issue 재사용, 실패 후 재개, 태스크 문서에 원격 Issue 링크 기록을 정의한다.
- GitHub Actions에 Issue 생성 훅을 추가한다. 첫 버전은 등록 형식을 읽기 전용으로 검증하고 Actions 실행 요약에 결과를 남긴다.

# Out of Scope

- Task 347 등 과거 태스크의 일괄 등록, 양방향 상태 동기화, Issue로부터 자동 코딩·배정, PR·브랜치 보호 변경, 외부 웹훅 수신 서버 구축.

# Requirements

- 새 태스크 파일과 필수 원장 기록을 검증한 뒤 스킬을 호출한다. 일반 상태 조회와 기존 태스크 편집은 신규 등록을 트리거하지 않는다. 대상 저장소와 등록 권한을 확인한 뒤 연결된 GitHub Issue 도구를 우선 사용한다. 구현 시 가용 도구와 권한을 확인한다.
- 제목은 `[Task NNN] 제목` 형식을 사용한다. 본문에는 고정 태스크 ID, 저장소 상대 경로, 목적, 핵심 범위와 인수 조건을 넣는다. 파일이 아직 기본 브랜치에 없으면 현재 문서 경로를 표시하고 접근 가능한 링크가 있는 것처럼 표현하지 않는다. 비밀값, 로컬 절대 경로, 내부 로그와 작업 문서의 불필요한 내용은 본문에 넣지 않는다.
- 저장소와 고정 태스크 ID를 기준으로 열림·닫힘 상태를 포함한 기존 Issue를 확인한다. 일치하는 Issue 하나는 재사용하고, 여러 개가 일치하면 충돌을 보고한다. 같은 태스크의 등록은 직렬화하고, 등록 응답이 불명확하면 먼저 기존 Issue를 다시 확인한다. 성공 시 Issue 번호와 URL을 태스크 문서에 기록한다. 실패 시 로컬 태스크를 보존하고 원인과 재시도 방법을 남긴다.
- 훅은 기본 브랜치에 등록된 GitHub Actions의 `issues.opened` 이벤트를 사용한다. 일반 Issue는 건너뛴다. Task Issue는 제목·본문의 태스크 ID와 `tasks/` 문서 경로 형식을 대조한다. 이 단계에서는 문서가 기본 브랜치에 게시되기 전에 Issue가 열릴 수 있다. 판정과 Issue 번호를 실행 요약에 기록한다. [GitHub Issues 이벤트](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#issues)
- Issue 본문·제목은 검증 데이터로만 읽는다. 훅은 최소 권한으로 실행한다. GitHub Actions의 기본 `GITHUB_TOKEN`으로 작성된 Issue는 이 이벤트를 다시 실행시키지 않으므로, 실제 Codex 등록 경로의 인증으로 훅이 실행되는지 확인한다. [GitHub 워크플로 트리거 규칙](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow)

# Status Tracking

## Before Implementation

- [x] Read `STATUS.md`.
- [x] Confirm the task matches the current phase and step.
- [x] Confirm the assigned task, write boundary, and shared starting revision where applicable.
- [ ] Confirm parallel work is allowed before starting any parallel tasks.
- [x] Record assumptions, blockers, or unclear status items before coding.

## After Implementation

- [x] Worker records results in the handoff below. The integrator reconciles root state at integration.
- [ ] Mark checklist items complete only when acceptance criteria and verification are satisfied.
- [x] Leave uncertain items open and document the uncertainty.
- [x] Confirm the next step is accurate or explicitly left undecided.

# Acceptance Criteria

- 격리 검증용 신규 태스크에서 Issue가 하나 생성되고 번호·URL이 기록된다. 동일 태스크 재실행 또는 응답 유실 후 재개에서 기존 Issue를 찾고 중복을 만들지 않는다.
- 새 Task Issue의 생성 이벤트로 Actions 검사가 실행된다. 정상, ID·경로 불일치, 일반 Issue의 실행 결과에 각각 통과, 실패, 건너뜀이 나타난다.
- Issue 생성 권한이 없거나 대상 저장소가 다를 때 로컬 태스크가 유지되고 원격 등록 상태가 명확히 보고된다.

# Required Tests

## Unit Tests

- 본문에 포함할 필드, 태스크 ID·경로 대조, 일반 Issue 필터, 작업과 무관한 텍스트 처리를 검증한다.

## Integration Tests

- 모의 GitHub로 신규 생성, 닫힌 기존 Issue 재사용, 중복 후보·응답 불명확·권한 오류를 검증한다. 승인된 검증용 저장소에서 등록 경로와 실제 Actions 실행을 한 번 연결해 확인한다.

## Contract Tests

- 스킬이 게시하는 고정 ID·상대 경로의 형식과 훅이 검증하는 형식을 대조한다. 태스크 문서에 기록한 번호·URL과 훅 실행이 같은 Issue를 가리키는지 확인한다.

## Safety Tests

- Issue 본문에 셸 명령이나 지시문이 포함된 입력, 미게시 정보·비밀값이 섞인 로컬 문서, 대상 저장소 불일치에서 허용된 동작을 검증한다.

# Review Checklist

- Scope respected.
- Requirement matched.
- Role ownership respected.
- Architecture boundaries respected.
- Data contract respected where applicable.
- No hardcoded secrets.
- No real order execution unless explicitly requested.
- No unnecessary abstractions.

# Verification

구현 배정 후 `skill-creator`의 스킬 검증과 위 모의 검사를 실행한다. 승인된 검증용 저장소의 Issue·Actions 실행 URL로 호스팅 환경 동작을 확인한다. 실제 실행을 검증할 수 없다면 해당 인수 항목을 미검증으로 남긴다.

```bash
git diff --check
```

# Codex Self-Review Requirement

Before completion, run through `reviews/CODEX_SELF_REVIEW.md` and apply the project `verify-and-evaluate-task` skill. Include verification evidence and the four evaluation verdicts in the final summary.

# PR Review Requirement

Use `reviews/REVIEW_CHECKLIST.md` and `docs/06_PR_REVIEW_PROCESS.md` before merge.

# Worker Handoff and Integration

- Starting revision `1e4e84daf706ea8a52c69339964ea12a77bbf571`. [PR #192](https://github.com/ksngh/quant_backtest/pull/192) and [PR #193](https://github.com/ksngh/quant_backtest/pull/193) closed without merging. [PR #219](https://github.com/ksngh/quant_backtest/pull/219) recovers their Task 348 scope in one candidate and removes the previous trailing whitespace.
- `python3 -m unittest discover -s tests/workflow -v` passed 28 tests, including eleven Task 348 tests. Review regressions cover ordinary titles and ambiguous or incomplete remote records. The fake connector checks the reviewed public payload, one creation, response-loss recovery during indexing delay, permission denial and repository mismatch. Pending reservations survive process and temporary-directory changes within the same clone, and a second worktree cannot submit during interrupted receipt recovery. `git diff --check`, Gitleaks, the skill validator, and workflow trigger and permission checks passed. [Issue #185](https://github.com/ksngh/quant_backtest/issues/185) provides historical registration and reuse evidence.
- Deployment remains subject to independent review and required CI on the updated candidate. Hosted `issues.opened` acceptance is pending. After deployment, verify a new valid Issue and its receipt plus the mismatch and ordinary cases. Record the Issue and Actions evidence before closing the task and releasing Task 349.
- The integrator records the combined outcome in the root ledgers.

# Completion Summary Required

- files changed
- implementation summary
- tests added or updated
- tests run
- Codex self-review result
- known limitations
- recommended next task

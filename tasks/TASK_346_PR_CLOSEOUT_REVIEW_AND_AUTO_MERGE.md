# Task 346 — 작업 종료 PR 생성과 검토·머지 자동화

# Goal

할당 작업의 검증을 마치면 작업별 PR을 올린다. GitHub에서 테스트를 독립 실행하고, Codex 채팅에서 최신 리비전을 리뷰한 뒤 검토한 커밋을 GitHub에서 자동으로 머지한다.

# Source Requirement

2026-11-28 오너 요청. 작업 종료 시 PR 작성까지 진행하고, PR이 올라오면 훅으로 확인하고 머지하며, 승인 기준을 정한다. 후속 요청에 따라 민감 변경을 포함한 모든 PR은 최신 커밋의 자동 리뷰와 필수 CI 통과를 기준으로 반영한다.

## 2026-11-29 owner decision

Use a standalone GitHub Actions **Task CI** check and review the exact PR in Codex chat. Retire the GitHub model reviewer, App verdict publisher and hosted merge job. Codex records the reviewed head, base and test merge SHAs, rechecks them before merging, and requests an exact-head squash after the required tests pass. GitHub enforces the required test check on the up-to-date PR.

Independent review identified that the PR could edit a native Actions check, and that a queued native auto-merge could outlive a chat verdict. Keep the existing App only as a trusted CI publisher. The protected-base job checks the exact current merge candidate and sends only `task-346/ci`. The CI runner receives no credentials. After review and passing CI, Codex automatically requests a squash merge for the reviewed head, without leaving a merge request armed across another push.

Cutover acceptance supersedes the former model review. Disable the old workflow and verify that no open PR has an armed native auto-merge request before switching the required checks. For the one transition, a trusted local session verifies the preview against the independently reviewed candidate and uses the existing App to publish that actual test result on the candidate. Retire only the review check and continuously require the App-sourced `task-346/ci`, retaining strict, PR, conversation and administrator protection. Dispatch the trusted CI for every open PR against its latest GitHub candidate. Record conflicts and failed checks.

# Extracted Roles

- Owner role: 저장소 운영 정책과 필수 자동 검사 기준 결정.
- Supporting roles: Codex는 작업 완료 증거와 PR 생성을 담당한다. GitHub의 PR 이벤트는 검토와 CI를 시작하고 보호 규칙과 auto-merge는 머지 조건을 집행한다.
- Forbidden roles: PR 작성자 자가 승인, 브랜치 보호 우회, 거래 실행, 운영 데이터 변경.

# Context

Task 345의 `verify-and-evaluate-task`를 작업 종료 검증에 재사용한다. PR 본문은 `.github/pull_request_template.md`를 따르고, 리뷰는 `docs/06_PR_REVIEW_PROCESS.md`와 `reviews/REVIEW_CHECKLIST.md`를 사용한다. 현재 작업 트리에 여러 태스크의 로컬 변경이 있으므로 구현용 PR은 기본 브랜치 기준으로 범위를 분리한다. GitHub 관리자 권한, 플랜, 브랜치 보호 설정, 리뷰 수단과 Codex 클라이언트의 프로젝트 훅 지원·신뢰 상태는 구현 시 확인한다.

# Scope

- 저장소 범위 Codex `Stop` 훅, 작업 종료 절차, PR 이벤트 기반 검토와 CI, GitHub auto-merge 연동과 보호 규칙.
- PR 본문에 태스크 ID, 인수 조건의 증거, 네 관점 평가, self-review 결과와 남은 제한을 기록한다.
- 권한과 도구가 준비된 환경에서 일반·민감 변경의 자동 머지, 재실행과 보류 경로를 검증한다.

# Out of Scope

- 과거 PR 일괄 머지, 기본 브랜치 직접 push, 관리 권한 우회, 전략·백테스트·거래 로직 변경, 운영 DB나 거래소 호출.

# Requirements

- Codex `Stop`은 턴 종료 이벤트다. 할당 작업과 종료 검증 증거, 게시 대상 브랜치와 검증 대상 커밋을 확인할 수 있을 때만 PR 생성 절차를 이어간다. 답변, 중간 보고, 실패·미검증 상태, 별도 작업 변경이 섞인 경우에는 게시하지 않는다. 같은 작업으로 재실행하면 기존 PR을 재사용하고 훅 반복 호출을 끝낸다.
- 기본 브랜치와 PR 커밋 사이의 diff가 태스크 범위와 일치해야 한다. 필수 인수 조건과 검사가 모두 통과해야 한다. 네 관점 평가에는 근거를 붙이고, 확인할 수 없는 필수 항목은 보류한다. 권고 수준의 형식·효율 의견은 PR에 기록한다.
- PR 열림·재열림·새 커밋 이벤트에서 GitHub 검토와 CI를 실행한다. 필수 검사에는 변경 영역에 해당하는 테스트, 계약·문서 일관성, 비밀값·`.env`·실거래 경계 확인을 포함한다. PR 작성자와 다른 평가 에이전트가 최신 커밋에서 요구사항·역할·아키텍처·계약 위반 및 회귀를 확인한다. 전용 App이 해당 커밋에 대한 판정과 근거를 PR 리뷰에 남긴 뒤에만 해당 커밋의 필수 리뷰 상태를 성공으로 게시한다.
- 모든 변경은 최신 커밋의 필수 검사와 리뷰가 통과하고, 충돌·차단 리뷰·미해결 리뷰 대화가 해소되면 자동 머지한다. 새 커밋이 올라오면 다시 검증한다. 필수 검사 실행이 누락되거나 판정이 불명확하면 머지를 보류한다.
- 실거래·주문 경계, 시크릿·권한, CI·훅·머지 규칙, DB 스키마·공개 계약의 변경에도 같은 필수 CI·자동 리뷰를 적용한다. 사람 승인 수는 0으로 설정한다. 리뷰 또는 필수 검사가 누락되면 보류 이유를 기록한다.
- 자동 머지는 GitHub의 기본 브랜치 보호 규칙을 적용한다. PR 이벤트에서 리뷰·검사와 머지 권한을 최소화한다. 쓰기 권한을 가진 실행 경로에서는 PR 브랜치의 코드나 스크립트를 실행하지 않는다. PR 본문, diff 및 댓글은 검토 대상 데이터로 취급한다.

# Status Tracking

## Before Implementation

- [x] Read `STATUS.md`.
- [x] Confirm the task matches the current phase and step. This is a workflow follow-up to Task 345.
- [x] Confirm the current active task is recorded or should be updated. Task 346 was assigned for implementation and PR review.
- [ ] Confirm parallel work is allowed before starting any parallel tasks.
- [x] Record assumptions, blockers, or unclear status items before coding.

## After Implementation

- [x] Update `STATUS.md` if the phase, step, goal, active task, blocker, open question, or completion state changed.
- [ ] Mark checklist items complete only when acceptance criteria and verification are satisfied.
- [x] Leave uncertain items open and document the uncertainty.
- [x] Confirm the next step is accurate or explicitly left undecided.

# Acceptance Criteria

- GitHub의 독립 Task CI가 실제 PR의 머지 후보를 검사한다. 같은 리비전의 스캔과 필요한 테스트가 성공해야 필수 검사가 통과한다.
- GitHub 모델 리뷰, App의 리뷰 게시 및 기존 머지 잡은 종료한다. Codex 채팅에 정확한 리비전의 리뷰가 기록되고, 새 필수 CI와 브랜치 보호가 통과하면 해당 커밋만 자동으로 머지한다.
- 기존 열린 PR의 현재 후보에서 CI를 다시 확인한다. GitHub가 후보를 만들 수 없는 충돌은 PR별로 기록한다.

# Required Tests

## Unit Tests

- PR 게시 및 재사용과 독립 CI의 정확한 SHA·권한·비밀값 검사 조건을 검증한다.

## Integration Tests

- 새 PR에서 독립 CI, 채팅 리뷰와 검토한 커밋의 자동 머지, 기존 PR의 CI 재실행 여부를 확인한다.

## Contract Tests

- 첫 전환에서 필수 체크 출처를 검증하고 전후 보호 설정을 대조한다.

## Safety Tests

- 비밀값·중간 커밋의 `.env`·오래된 머지 후보가 CI를 통과하지 않아야 한다. 워크플로에서 리뷰 키나 쓰기 자격 증명이 사용되지 않아야 한다.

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

- 워크플로 테스트, YAML/Bash 검사, Gitleaks, `git diff --check`를 실행한다.
- 실제 PR의 체크 출처, 실행 리비전과 결과, 네이티브 머지 또는 차단 상태를 기록한다.

# Codex Self-Review Requirement

Before completion, run through `reviews/CODEX_SELF_REVIEW.md` and include the result in the final summary.

# PR Review Requirement

Use `reviews/REVIEW_CHECKLIST.md` and `docs/06_PR_REVIEW_PROCESS.md` before merge.

# Completion Summary Required

- files changed
- implementation summary
- tests added or updated
- tests run
- Codex self-review result
- known limitations
- recommended next task

# Implementation Handoff

- Added the Codex Stop hook, read-only PR CI, and protected-base automated review. The follow-up removes the independent approval rule and applies the same checks to every task PR.
- Local regression tests cover protected CI, immutable task selection, stale and missing evaluations, missing receipt criteria, hidden .env path history, agreed spec loading, and closeout retries. They also cover posted evidence and verdict binding, clean and mixed worktrees, receipt and SHA matching, PR reuse, secret scanning failure, missing protection, exact check sources, zero required human approvals, and the protected checkout boundary.
- The repository's automatic review uses a dedicated App and credentials in a protected environment. The initial PR requires a Codex code review of the exact proposed tree plus GitHub CI. Full rollout remains open until the dedicated review status and a real protected automatic merge are observed.
- Follow-up addresses the prior independent findings by isolating proposed-code execution from the Actions runtime, binding the head to one PR and both statuses to its tested merge commit, requiring authenticated owner assignment, and running downstream backtest integration tests for strategy changes. Published task scope and spec references come from the protected base.
- Next step: verify and land the bootstrap PR, then configure the review environment and verify protected auto-merge using the [rollout steps](../docs/11_TASK_PR_AUTOMATION.md).

## Gitleaks runner compatibility

- PR #183's [protected review run](https://github.com/ksngh/quant_backtest/actions/runs/46134525003/job/140946754602) failed before scanning with `exec format error`. The published digest resolved directly to the ARM64 image on an AMD64 runner. Pin the same Gitleaks release by its published multi-platform index.
- Verified the exact image as Linux AMD64. Its version was v8.30.1. The scan of PR #183 head `23a06fa` returned 0. A separate synthetic credential fixture returned 1. The existing scan range, deny behavior, redaction and isolated mount are preserved. The local workflow suite passed 27 tests.
- The hosted publisher separately reported a missing App ID. Deploy the reviewed compatibility fix and place the dedicated App configuration, then rerun the protected workflow before evaluating automatic merge.

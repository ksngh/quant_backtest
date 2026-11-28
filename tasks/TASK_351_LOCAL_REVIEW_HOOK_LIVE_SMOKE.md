# Task 351 — Verify the local review hook on a real PR

**GitHub Issue** [#190](https://github.com/ksngh/quant_backtest/issues/190)

# Goal

Publish one documentation-only fixture through the Task 346 Codex Stop hook and observe a separate reviewer saving a result for the published revision.

# Agreed Requirement and Decisions

The owner trusted the Codex hook and requested a live test PR with the existing branch protection in effect.

# Extracted Roles

- Owner role: Authorize one test PR.
- Supporting roles: The author verifies the fixture, the Stop hook publishes it, and a separate Codex session reviews it.
- Forbidden roles: Change protection settings, publish required App statuses, or merge the test PR.

# Context

Task 346 installed the local reviewer. A fresh documentation-only task isolates live publication and review from the hosted auto-merge rollout.

# Module Impact and Dependencies

- Writable path: this task document. The fixture adds no runtime module or contract.
- Read-only dependencies: the protected-base task template and Task 346's local closeout hook and review skill.
- Verification uses the existing workflow tests, Gitleaks and the live publication readback. A shared multi-module specification is not applicable.

# Scope

- This fixture task document and its Issue receipt.

# Out of Scope

- Production code, workflow settings, data, and automatic merge.

# Requirements

- Use the current protected default branch and one committed Markdown file.
- After publication, compare the PR number, base and head to the saved review, confirm the separate session ran, and record the live evidence in Task 346.

# Status Tracking

## Before Implementation

- [x] Read `STATUS.md`.
- [x] Confirm the task matches the current phase and step.
- [x] Confirm the assigned task, its single-file write boundary and the current protected base.
- [x] Confirm parallel work is allowed before starting parallel tasks. No parallel writers are needed for the fixture.
- [x] Record the single-PR scope and the requirement to preserve GitHub protection.

## After Implementation

- [ ] Worker records results in the handoff below. The integrator reconciles root state at integration.
- [ ] Mark checklist items complete after live publication, candidate readback and review result verification.
- [ ] Leave uncertain items open and document the uncertainty.
- [ ] Confirm the next step after live verification.

The checks below apply to the fixture before publication. The live review and readback follow publication.

# Acceptance Criteria

- The fixture adds exactly one Markdown task document on the protected base.

# Required Tests

## Unit Tests

- Check the fixture's required task headings and numeric task ID.

## Integration Tests

- Run the existing local workflow tests on the exact base plus fixture.

## Contract Tests

- Verify that the changed path matches the fixture task ID and the first commit subject.

## Safety Tests

- Verify that the fixture changes no executable files and passes the secret scan.

# Review Checklist

- Check scope, requirement match and author/reviewer responsibilities.
- Confirm the fixture is documentation-only with no runtime, architecture or data contract change.
- Check for secrets and changes to real order execution. Confirm the fixture adds no abstraction or dependency.
- Check that the local reviewer evaluates the published commit while GitHub protection applies independently.

# Verification

- Run `git diff --check` across the fixture commit.

# Codex Self-Review Requirement

Use the project self-review checklist and record that only the fixture document was changed.

# PR Review Requirement

Use the project review process and checklist to assess the fixture. Record the separate Codex review in the Task 346 handoff.

# Worker Handoff and Integration

- The worker records the PR, its exact base and head, the local verdict, verification commands and outcomes, and anything deferred.
- The integrator verifies the local result and protection readback, then updates the project ledgers and Task 346 while preserving the disposition of the other PRs.

# Completion Summary Required

- Changed file and fixture verification
- Live PR, reviewed revision, saved result and verdict
- Status of the existing branch protection
- Remaining work

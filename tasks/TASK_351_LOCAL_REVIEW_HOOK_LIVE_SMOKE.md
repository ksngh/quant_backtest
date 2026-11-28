# Task 351 — Verify the local review hook on a real PR

**GitHub Issue** [#190](https://github.com/ksngh/quant_backtest/issues/190)

# Goal

Publish one documentation-only fixture through the Task 346 Codex Stop hook and observe a separate reviewer saving a result for the published revision.

# Source Requirement

The owner trusted the Codex hook and requested a live test PR with the existing branch protection in effect.

# Extracted Roles

- Owner role: Authorize one test PR.
- Supporting roles: The author verifies the fixture, the Stop hook publishes it, and a separate Codex session reviews it.
- Forbidden roles: Change protection settings, publish required App statuses, or merge the test PR.

# Context

Task 346 installed the local reviewer. A fresh documentation-only task isolates live publication and review from the hosted auto-merge rollout.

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
- [x] Record the active task and the single-PR scope.

## After Implementation

- [ ] Record the published PR and exact local result.
- [ ] Update the project ledgers after the live checks finish.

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

- The fixture is documentation-only and contains the task and verification scope.
- The local reviewer evaluates the published commit. GitHub protection applies independently.

# Verification

- Run `git diff --check` across the fixture commit.

# Codex Self-Review Requirement

Use the project self-review checklist and record that only the fixture document was changed.

# PR Review Requirement

Use the project review process and checklist to assess the fixture. Record the separate Codex review in the Task 346 handoff.

# Completion Summary Required

- Changed file and fixture verification
- Live PR, reviewed revision, saved result and verdict
- Status of the existing branch protection
- Remaining work

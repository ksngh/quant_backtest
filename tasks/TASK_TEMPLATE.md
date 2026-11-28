# Task Template

# Goal


# Agreed Requirement and Decisions

Summarize the intended behavior and resolved choices in your own words. Keep user messages and transcripts out of this document. Resolve material ambiguity with the owner before finalizing dependent work.


# Extracted Roles

- Owner role:
- Supporting roles:
- Forbidden roles:

# Context


# Module Impact and Dependencies

- Writable module and owned source/test paths:
- Affected consumers and read-only dependencies:
- Affected contracts, tests and prerequisite tasks:
- Shared spec path (required for multi-module work):
- Read and implement against the linked spec. Coordinate any required contract revision before continuing dependent work.

# Scope

- 

# Out of Scope

- 

# Requirements

- 

# Status Tracking

## Before Implementation

- [ ] Read `STATUS.md`.
- [ ] Confirm the task matches the current phase and step.
- [ ] Confirm the assigned task, write boundary, and shared starting revision where applicable.
- [ ] Confirm parallel work is allowed before starting any parallel tasks.
- [ ] Record assumptions, blockers, or unclear status items before coding.

## After Implementation

- [ ] Worker records results in the handoff below. The integrator reconciles root state at integration.
- [ ] Mark checklist items complete only when acceptance criteria and verification are satisfied.
- [ ] Leave uncertain items open and document the uncertainty.
- [ ] Confirm the next step is accurate or explicitly left undecided.

# Acceptance Criteria

- 

# Required Tests

## Unit Tests

- 

## Integration Tests

- 

## Contract Tests

- 

## Safety Tests

- 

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

Default:

```bash
pytest
```

# Codex Self-Review Requirement

Before completion, run through `reviews/CODEX_SELF_REVIEW.md` and include the result in the final summary.

# PR Review Requirement

Use `reviews/REVIEW_CHECKLIST.md` and `docs/06_PR_REVIEW_PROCESS.md` before merge.

# Worker Handoff and Integration

- Worker records acceptance status, exact commands and outcomes (including failed, skipped or deferred checks), blockers, and remaining work.
- Integrator records combined verification and disposition for this task. Update the root ledgers at integration and preserve other active or blocked tasks.

# Completion Summary Required

- files changed
- implementation summary
- tests added or updated
- tests run
- Codex self-review result
- known limitations
- recommended next task

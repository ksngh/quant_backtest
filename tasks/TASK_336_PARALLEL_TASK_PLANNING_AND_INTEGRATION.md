# Task 336 — Parallel task planning and integration

# Goal

Define how agents clarify a requirement, split it by module, and integrate independently verified work into the project record.

# Agreed Requirement and Decisions

Repository records contain normalized goals and decisions. A module worker owns its implementation and verification record. The integrator owns the shared state. Multi-module work uses a common specification.

# Extracted Roles

- Owner resolves product, research, or scope decisions that repository evidence cannot settle.
- Planner identifies dependencies and write boundaries and prepares the shared specification and module tasks.
- Module worker reads the assigned task and referenced specification, implements its slice, and records verification in the task.
- Integrator checks compatibility, reconciles the combined result, and updates the shared records. One person or agent can perform several roles sequentially.

# Context

At intake, the instructions allowed independent parallel tasks but required every worker to update the same root ledgers. The task template also allowed agents to record assumptions without distinguishing material questions of intent. Task 336 is a documentation change within the project workflow.

# Module Impact and Dependencies

- Writable module: project workflow documentation, including its intake, role, task, test-plan and review templates.
- Consumers: backend, frontend and research task authors and reviewers. No application module requires edits.
- Read-only inputs: existing tasks and contracts. No cross-module implementation spec is needed for this documentation change.

# Scope

- Align `AGENTS.md`, `tasks/TASK_TEMPLATE.md`, and `docs/10_CODEX_COMMAND_GUIDE.md`. Align directly affected requirement intake, role extraction, test-plan, workflow and review guidance, including removal of original-request capture.

# Out of Scope

- Plugin installation, changes to historical tasks, application code, trading logic, database writes, or backtest execution.

# Requirements

1. Before finalizing tasks, check existing code, contracts and decisions for answers. Ask the owner a focused question when plausible interpretations would change scope, observable behavior, or acceptance criteria. Explain the decision and give a recommendation when useful. Record the normalized decision, exclude original prompts and transcripts, and wait to start dependent work until it is resolved.
2. Include an impact assessment when creating a task. Identify the module that will change, downstream readers or callers, affected contracts and tests, and prerequisites. Distinguish a module that consumes an existing interface from one that actually needs edits.
3. When several modules are affected, use one shared specification accessible to all workers before parallel implementation. Extend the relevant existing contract when appropriate. Record expected behavior, module boundaries, interface/data semantics, compatibility, cross-module acceptance criteria, and sequencing. Make the specification and task documents available at the shared starting revision.
4. Split implementation into tasks with one writable module each. Name its owned source and tests, read-only dependencies, prerequisite tasks, and the exact shared-spec path. Explicitly require reading and implementing against that spec. Give shared contracts a single owner and resolve changes to them before dependent work proceeds. If a worker discovers a required change outside its module, report it for replanning.
5. Give each task a handoff section for changes, acceptance status, exact test commands and outcomes, skipped or failed checks, blockers, and remaining work. Workers update their own task document. The integrator reconciles these handoffs at merge, records combined checks where applicable, and updates `STATUS.md`, `PROJECT_HISTORY.md`, and `BACKLOG.md` according to their existing purposes. Preserve unrelated active tasks and do not mark partial or unverified work complete. In a standalone task the same agent can perform the integration step.

# Status Tracking

## Before Implementation

- [x] Read root state and workflow instructions. Checked both worktrees for task-number collisions.
- [x] Identified the affected area as repository workflow documentation.
- [x] Task assigned for execution. The requirement-record change applies prospectively to repository artifacts.

## After Implementation

- [x] Review all active instructions for conflicting worker and integrator duties.
- [x] Record changed files, verification, blockers, and next work in this task.
- [x] Reconcile shared state at integration and verify completion criteria.

# Acceptance Criteria

- An unclear request with two materially different outcomes produces an owner question before dependent tasks are finalized. Facts available in the repository do not generate owner questions.
- A single-module change names its owned module and affected consumers. A backend/frontend change produces one shared API spec and two disjoint implementation tasks, each explicitly bound to the same spec.
- A worker can submit a verified handoff without editing a root ledger. Merging one task while another remains blocked preserves both states. The command guide, template, self-review, and completion rules agree on ownership.

# Required Tests

## Unit Tests

- Documentation only. Review an example single-module task against the revised template.

## Integration Tests

- Walk through a two-module example from clarification to integration, including one failed or deferred check.

## Contract Tests

- Check that both example module tasks reference the same specification and own disjoint implementation paths.

## Safety Tests

- Verify that strategy-document prerequisites, live-trading exclusions and the ban on concurrent shared-contract edits remain in force.

# Review Checklist

- [x] Requirements and role ownership match the owner's request.
- [x] No unrelated changes, runtime behavior, credentials, or trading operations.
- [x] No conflicting instructions require workers to edit the integration ledgers.

# Verification

```bash
git diff --check
rg -n 'STATUS\.md|PROJECT_HISTORY\.md|BACKLOG\.md|[Ss]hared spec|[Ii]ntegrat|[Cc]larif' AGENTS.md tasks/TASK_TEMPLATE.md docs/10_CODEX_COMMAND_GUIDE.md reviews/CODEX_SELF_REVIEW.md docs/06_PR_REVIEW_PROCESS.md
```

The handoff below records the results of these checks.

# Codex Self-Review Requirement

Use `reviews/CODEX_SELF_REVIEW.md` and record the result before completion.

# PR Review Requirement

Use `reviews/REVIEW_CHECKLIST.md` and `docs/06_PR_REVIEW_PROCESS.md` before merge.

# Worker Handoff and Integration

- Completed the workflow documentation change. Updated root `AGENTS.md`, `tasks/TASK_TEMPLATE.md`, `requirements/REQ_TEMPLATE.md`, `tests/TEST_PLAN_TEMPLATE.md`, `roles/ROLE_MAP.md`, the requirement/role/PR/workflow/command guides (docs 01, 02, 06, 07 and 10), and both review checklists. Integration updated the three root ledgers and this task.
- Single-module walkthrough: a downloader validation fix owns the market-data module and its tests. The API is a read-only consumer. The worker records the exact test invocation and outcome in the task. No second implementation task is needed.
- Cross-module walkthrough: if the dashboard must distinguish unavailable chart data from an empty result, the planner checks existing semantics first and asks the owner if the intended display is unclear. The contract owner specifies the data semantics and UI acceptance in `docs/api/API_CONTRACT.md`. Both task documents link that revision. The backend task owns `backend/` and its tests, the frontend task owns `frontend/` and its tests. If the backend passes but the frontend check fails, each worker records its own evidence. The integrator keeps the frontend and combined criterion open and records the backend disposition separately.
# Completion Summary Required

- Verification: `git diff --check` passed. Reviewed the ownership search under Verification, checked new task headings against the template, and checked the active templates for obsolete request-copy fields. Both walkthroughs passed as documentation reviews. No application tests added or run.
- Self-review: scope is confined to project workflow records. Checked the strategy-document prerequisite, serial shared-contract ownership and trading safety boundaries. No outstanding blocker. Existing historical records are outside scope. Next step: use the revised template for the next assigned task.

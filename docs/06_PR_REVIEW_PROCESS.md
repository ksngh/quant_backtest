# Purpose

PR review verifies that a task is complete, scoped, tested, safe, and consistent with architecture.

# Review Steps

1. Read the agreed requirement and the referenced shared spec, where applicable.
2. Read task file.
3. Inspect changed files.
4. Check task scope.
5. Check role ownership.
6. Check architecture boundaries.
7. Check tests.
8. Check safety.
9. Check the worker handoff. At integration, verify combined behavior and reconcile the root ledgers without closing unrelated or unverified work.
10. Approve, request changes, or create follow-up task.

# Required PR Summary

- Requirement
- Task
- What changed
- What did not change
- Tests run
- Codex self-review result
- Safety notes
- Known limitations
- Follow-up tasks

# Review Decision Types

- Approve
- Request changes
- Follow-up task

# Strict Trading Review Areas

- API keys are not hardcoded.
- `.env` files are not committed.
- Live order execution is absent unless explicitly requested by the task.
- Exchange order endpoints are not called by market data, strategy, backtest, or paper trading code.
- Paper trading does not use live exchange clients.
- Binance candle downloader uses historical data endpoints only and does not use order endpoints.

# Verified task PRs

An independent reviewer records the head, base and GitHub test merge SHAs in Codex chat with the task's acceptance evidence and review decision. After a passing review, Codex waits for the App-sourced standalone CI result on the same candidate and submits a head-matched squash merge to GitHub. A changed candidate needs a fresh review. Apply the same checks to sensitive changes. [Task PR automation](11_TASK_PR_AUTOMATION.md)

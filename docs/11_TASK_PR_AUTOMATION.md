# Task PR automation

Before closeout, finish the assigned task's required checks and the Outcome, Process, Style and Efficiency evaluation. Use the project `verify-and-evaluate-task` skill when available. Include the test outputs and self-review in the task handoff.

## Publish a task PR

Start from the latest `origin/master` on a branch named `codex/task-<number>-<slug>`. Use a linear task branch and commit only the task's authorized changes in a clean worktree. Begin the first commit subject with `Task <number>:` so the review assignment is bound to the commit history. The hook verifies the commit, base, and approved path list, scans the commits for secrets, and reuses an existing PR for the branch. It adds a metadata-only commit with `Task-PR: <number>` and `Task-CI-Base: <base-sha>` trailers after GitHub allocates the PR number. It preserves the verified tree and records both revisions in the PR body. It needs Python 3.10+, Gitleaks and an authenticated GitHub CLI with Git push access.

Record the verified commit with `python3 .codex/hooks/task_closeout.py record /path/to/receipt.json`. Keep the receipt outside the worktree. Use full Git SHAs and the exact approved path list. Provide one passing evidence entry per mandatory line in Acceptance Criteria, Required Tests and Verification. Copy each criterion from the task, omitting its list marker. The hook checks for omitted criteria. The following example illustrates the schema.

```json
{
  "task": "tasks/TASK_346_PR_CLOSEOUT_REVIEW_AND_AUTO_MERGE.md",
  "title": "Automate task PR closeout",
  "base": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "head": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "paths": ["tasks/TASK_346_PR_CLOSEOUT_REVIEW_AND_AUTO_MERGE.md", "docs/11_TASK_PR_AUTOMATION.md"],
  "summary": "Describe the authorized changes and handoff.",
  "unchanged": "List the applicable scope exclusions.",
  "required_checks": [
    {"criterion": "<exact acceptance or verification line>", "status": "PASS", "evidence": "Record the expected result, observed result, and test evidence."}
  ],
  "evaluation": {
    "Outcome": {"status": "PASS", "evidence": "Record the acceptance evidence."},
    "Process": {"status": "PASS", "evidence": "Record the scope and workflow evidence."},
    "Style": {"status": "PASS", "evidence": "Record the formatting and contract evidence."},
    "Efficiency": {"status": "PASS", "evidence": "Record the re-run evidence."}
  },
  "self_review": "Record the review against reviews/CODEX_SELF_REVIEW.md.",
  "safety_notes": "Record applicable safety checks.",
  "limitations": "Record any remaining non-blocking limitations.",
  "follow_up": "List follow-up tasks if applicable."
}
```

Review and trust the project hook in the Codex client's hook controls. In the final task summary, include the exact line emitted by `record`, `Task PR ready: <head SHA>`, to trigger the Stop hook. Informational turns do not have this marker. Refresh the receipt after any commit change and after updating the branch. A retry reuses the PR. When updating an already-published branch requires a rebase, update only that task branch with a lease against the observed remote head, then run verification and refresh its receipt. If the local hook is unavailable, use the same checks before opening the PR manually. An owner opening a PR from a branch in this repository records the task assignment for this workflow. For a manually opened PR, record the same trailers in a metadata-only commit after the PR exists. Use the reviewed-head merge procedure after reviewing the published revision in Codex. Incomplete work that the owner has explicitly requested for review can go up as a manual PR with its limitations recorded.

## GitHub checks and automatic merge

`Task CI` runs on PR events targeting `master`, including moves to that branch, and can be dispatched from `master` for any open PR. It verifies and tests the exact GitHub merge candidate with isolated containers and no credentials. A separate trusted job uses the existing App solely to publish `task-346/ci` on a still-current master merge candidate. The publisher never checks out proposed code. For a head with a `Task-CI-Base` trailer, it publishes against that recorded base and mirrors the same result to the head for GitHub branch protection. The merge command verifies the result on the exact test merge candidate. The merge command requires that trailer, so a concurrent base update cannot inherit CI from the reviewed candidate. Older PRs can still rerun CI. The hosted model reviewer and its review status are retired.

Review the current PR in Codex chat. Record the reviewed head, base and GitHub test merge SHAs. After the independent review passes, let Codex run `python3 .github/task-automation/merge_reviewed_pr.py <number> <reviewed-head> <reviewed-base> <reviewed-merge>` from the trusted checkout. The command waits up to 25 minutes for `task-346/ci` and merges automatically once the recorded candidate passes. If the candidate changes, refresh the review before merging. It verifies that the App status links to the latest standalone run attempt for this PR and that the attempt completed successfully. A pending or failed refresh holds the merge even if an earlier run published success. It also checks strict branch freshness, conversation and administrator protections before requesting the head-matched squash. This automatically merges when the current reviewed SHA passes all GitHub protections. Run same-PR target changes, manual CI dispatches or reruns, and the merge one at a time in the owner-operated flow. GitHub matches the head atomically. Codex holds while an observed refresh is pending and checks the latest run again before submitting. Start a new review if the owner changes the target. Keep a blocked or changed head pending in chat. A native auto-merge request left armed across a later push could merge a revision the chat has never reviewed.

### Cutover from the hosted review

First disable the legacy review workflow. Cancel or wait for all of its queued and running executions. Verify that all legacy executions are terminal before checking for native auto-merge. Check all open PRs for an outstanding native auto-merge request and resolve any such request before changing the required checks. For the one transition PR, match the head, base and test merge SHAs against the independent review and the successful preview attempt. Verify that the head records that base. From a trusted local session, use the existing App to publish that actual result on the test merge SHA and mirror it to the base-bound head. Read back both App statuses and their preview attempt link before requesting the head-matched merge. Retire the review status requirement while continuously requiring the App-sourced test status. Keep the other protections in force.

To refresh existing PRs after rollout, dispatch `Task CI` on protected `master` with each open PR number. The workflow resolves the live Git branch tips. If GitHub is still serving an older test merge, the manual run can test the current merge tree locally. Only GitHub's current test merge can publish the required App status. Conflicts stop at checkout. Dispatch on the current protected `master`. GitHub reruns keep their original workflow commit, so an older master dispatch is rejected after master advances.

# Task PR automation

Before closeout, finish the assigned task's required checks and the Outcome, Process, Style and Efficiency evaluation. Use the project `verify-and-evaluate-task` skill when available. Include the test outputs and self-review in the task handoff.

## Publish a task PR

Start from the latest `origin/master` on a branch named `codex/task-<number>-<slug>`. Use a linear task branch and commit only the task's authorized changes in a clean worktree. Begin the first commit subject with `Task <number>:` so the review assignment is bound to the commit history. The hook verifies the commit, base, and approved path list, scans the commits for secrets, and reuses an existing PR for the branch. It adds a metadata-only commit with a single `Task-PR: <number>` trailer after GitHub allocates the PR number. It preserves the verified tree and records both revisions in the PR body. It needs Python 3.10+, Gitleaks and an authenticated GitHub CLI with Git push access.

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

Review and trust the project hook in the Codex client's hook controls. In the final task summary, include the exact line emitted by `record`, `Task PR ready: <head SHA>`, to trigger the Stop hook. Informational turns do not have this marker. Refresh the receipt after any commit change and after updating the branch. A retry reuses the PR. When updating an already-published branch requires a rebase, update only that task branch with a lease against the observed remote head, then run verification and refresh its receipt. If the local hook is unavailable, use the same checks before opening the PR manually. An owner opening a PR from a branch in this repository records the task assignment for this workflow. For a manually opened PR, include the PR number in the same commit trailer after the PR exists. Request native auto-merge after reviewing the published revision in Codex. Incomplete work that the owner has explicitly requested for review can go up as a manual PR with its limitations recorded.

## GitHub checks and auto-merge

`Task CI` runs independently on PR open, reopen, new commits and ready-for-review. It checks that the fetched GitHub test merge is the event's candidate and has the reported base and head. It scans committed history for secrets and `.env` paths, and runs the applicable tests inside isolated containers. The Actions job uses no write permissions or review secrets.

Review the current PR in Codex chat and record the reviewed SHA in the conversation. After review, request GitHub's native auto-merge with `gh pr merge <number> --auto --squash --match-head-commit <reviewed-head>`. Check the head again if the PR changes before the request. GitHub validates the required CI and branch protection before merging. The Stop hook only publishes the PR. It does not approve or merge it.

### Cutover from the App checks

Observe a successful standalone `Task CI` on the transition PR. Replace the two obsolete App check requirements with the observed `Task CI` check from GitHub Actions. Keep the base-up-to-date, PR, conversation and administrator protections. Disable the legacy workflow to stop new model reviews during cutover. Once the transition PR merges, refresh the open PRs against their current bases or rerun their existing standalone check. Record merge conflicts that prevent GitHub from generating a candidate.

# Task PR automation

Before closeout, finish the assigned task's required checks and the Outcome, Process, Style and Efficiency evaluation. Use the project `verify-and-evaluate-task` skill when available. Include the test outputs and self-review in the task handoff.

## Publish a task PR

Start from the latest `origin/master` on a branch named `codex/task-<number>-<slug>`. Use a linear task branch and commit only the task's authorized changes in a clean worktree. The hook verifies the commit, base, and approved path list, scans the commits for secrets, and reuses an existing PR for the branch. It needs Python 3.10+, Gitleaks and an authenticated GitHub CLI with Git push access. Reading branch protection and Actions variables requires additional GitHub permissions. If those reads are unavailable, the PR can open and auto-merge remains unarmed.

Record the verified commit with `python3 .codex/hooks/task_closeout.py record /path/to/receipt.json`. Keep the receipt outside the worktree. Use the exact, full SHA markers emitted by Git and the exact approved path list. The following example illustrates the schema.

```json
{
  "task": "tasks/TASK_346_PR_CLOSEOUT_REVIEW_AND_AUTO_MERGE.md",
  "title": "Automate task PR closeout",
  "base": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "head": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "paths": ["tasks/TASK_346_PR_CLOSEOUT_REVIEW_AND_AUTO_MERGE.md", "docs/11_TASK_PR_AUTOMATION.md"],
  "summary": "Describe the authorized changes and handoff.",
  "required_checks": [
    {"status": "PASS", "evidence": "State the requirement, expected result, actual result and test evidence."}
  ],
  "evaluation": {
    "Outcome": {"status": "PASS", "evidence": "Record the acceptance evidence."},
    "Process": {"status": "PASS", "evidence": "Record the scope and workflow evidence."},
    "Style": {"status": "PASS", "evidence": "Record the formatting and contract evidence."},
    "Efficiency": {"status": "PASS", "evidence": "Record the re-run evidence."}
  },
  "self_review": "Record the review against reviews/CODEX_SELF_REVIEW.md.",
  "limitations": "Record any remaining non-blocking limitations."
}
```

Review and trust the project hook in the Codex client's hook controls. In the final task summary, include the exact line emitted by `record`, `Task PR ready: <head SHA>`, to trigger the Stop hook. Informational turns do not have this marker. Refresh the receipt after any commit change and after updating the branch. A retry reuses the PR. If the local hook is unavailable, use the same checks before opening the PR manually. Incomplete work that the owner has explicitly requested for review can go up as a manual PR with its limitations recorded.

## GitHub checks

`Task CI` runs without write permissions or secrets. It always checks the diff and workflow tests and runs Python and frontend suites for affected paths. `Task review` reads the exact proposed diff and task from Git objects, scans the proposed commits with Gitleaks and sends the text to the OpenAI Responses API for a structured verdict. Only the protected base supplies executable review code. The verdict is posted against the proposed SHA as `task-346/review`. Click its Details link for the findings. A missing credential, failed scan, incomplete verdict or oversized diff blocks the review. A new commit requires new checks. Automated review is a status, and human approval is recorded in GitHub's review UI.

## Set up the repository

1. Land the initial workflow PR after an independent person reviews it. GitHub runs `pull_request_target` from the base branch, so run the first end-to-end check on a separate PR once the review workflow is present on `master`. Keep the setup and rollout task open until the end-to-end checks pass.
2. Install a dedicated GitHub App on this repository with **Commit statuses: write**. Set its numeric app ID as the repository Actions variable `TASK_REVIEW_APP_ID`. In the GitHub Actions environment `task-review`, set `TASK_REVIEW_APP_PRIVATE_KEY` and `TASK_REVIEW_OPENAI_API_KEY`. Restrict the environment's deployment branches to `master`. Keep the review key restricted to its OpenAI project. The review job sends the proposed task and diff to the model, with API response storage disabled.
3. Verify that both `Task CI` and the review App's `task-346/review` status appear on a test PR. On the classic `master` branch protection rule, require both by their named sources (GitHub Actions and the dedicated review App). Require the branch to be up to date, require PR reviews with zero unconditional approvals, require Code Owners approval, dismiss stale approvals, require resolved conversations, disallow bypass including administrators, and block force pushes and deletion. Other existing rules should remain in effect.
4. Enable **Allow auto-merge** and squash merging for the repository. Test a normal task PR and a sensitive one. Verify that a new commit invalidates old evidence, a failed or missing check blocks merging, and an independent Code Owner approval is required for a sensitive change. Capture the PR links, reviewed SHA, source of each check, and final merge state.

Sensitive paths are declared in the base branch's `.github/CODEOWNERS`. A reviewer needs write access and cannot approve their own PR. If the current code owner authors a sensitive PR, another authorized code owner must be available. A PR label cannot waive this rule. The Stop hook arms native auto-merge only after it can verify the base policy and PR head. Until setup is verified, leave this automation PR open for review.

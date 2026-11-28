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

Review and trust the project hook in the Codex client's hook controls. In the final task summary, include the exact line emitted by `record`, `Task PR ready: <head SHA>`, to trigger the Stop hook. Informational turns do not have this marker. Refresh the receipt after any commit change and after updating the branch. A retry reuses the PR. When updating an already-published branch requires a rebase, update only that task branch with a lease against the observed remote head, then run verification and refresh its receipt. If the local hook is unavailable, use the same checks before opening the PR manually. An owner opening a PR from a branch in this repository records the task assignment for this workflow. For a manually opened PR, include the PR number in the same commit trailer after the PR exists. The trusted workflow verifies the protection rule and merges the exact evaluated head when CI and review pass. Incomplete work that the owner has explicitly requested for review can go up as a manual PR with its limitations recorded.

## GitHub checks

`Task CI` provides provisional feedback on bootstrap PR #182. After rollout, the trusted workflow calls CI from the protected base. It runs the GitHub merge candidate in fresh containers with a read-only source mount and no Actions token, cache endpoint, runner files, or Docker socket. Workflow tests run on every eligible revision, and changes to strategies, indicators, patterns or risk also run the backtest integration suite. Only the dedicated App publishes the required `task-346/ci` status from this protected run. `Task review` reads the task assignment from the first proposed commit and loads the previously agreed task and specs from the PR merge candidate’s current protected base when available. An implementation PR uses a task already recorded on the protected base. A new-task PR can register its task and update the three ledgers. The reviewer reads the diff from Git objects, checks every proposed commit for `.env` paths, scans the proposed commits with Gitleaks and sends the text to a separate OpenAI evaluation with a structured verdict and evidence. Only the protected base supplies executable review code. The App posts its evidence and verdict as a review on the proposed head. It verifies the owner, repository, immutable PR-number binding and the current GitHub merge candidate, then publishes both required statuses on that test merge commit. Passing results stay pending until GitHub’s current protection and auto-merge settings meet the policy. The review status links back to the evidence. The merge job requests native auto-merge for that exact SHA. GitHub can wait for unresolved conversations and other branch requirements. A missing credential, failed scan, incomplete verdict or oversized diff blocks the review. A new commit requires new checks. Automated review is a required status for every task PR, including sensitive changes.

The publisher reads repository merge settings through GraphQL and classic branch protection through REST using the dedicated App. GitHub omits the two merge flags from this App's REST repository response. Both GraphQL flags and the required protection fields must pass explicitly. If a policy read fails, the publisher refreshes both required statuses on the checked merge candidate. Passing steps become pending and failed steps remain failing. The merge job stays blocked. The evaluator reports a numeric API HTTP status or a bounded response diagnostic when it cannot verify a verdict. It keeps the review unverified and omits the response body and credentials.

## Set up the repository

1. For the initial workflow PR, run Codex code review against the exact PR tree in a read-only environment and require GitHub Task CI on the same revision before merging. GitHub runs `pull_request_target` from the base branch. After the workflow is on `master`, use a separate PR to verify the required GitHub review status.
2. Install a dedicated GitHub App on this repository with **Commit statuses: write**, **Pull requests: write**, **Contents: read**, and **Administration: read**. Set its numeric app ID as the repository Actions variable `TASK_REVIEW_APP_ID`. In the GitHub Actions environment `task-review`, set `TASK_REVIEW_APP_PRIVATE_KEY` and `TASK_REVIEW_OPENAI_API_KEY`. Restrict the environment's deployment branches to `master`. Keep the review key restricted to its OpenAI project. The review job sends the proposed task and diff to the model, with API response storage disabled.
3. Verify that `task-346/ci` and `task-346/review` appear from the dedicated App on a test PR. Pending statuses identify the App during setup. On the classic `master` branch protection rule, require both statuses from that App. `Task CI` is the separate provisional Actions result. Require PRs and an up-to-date branch. Set required approvals to zero and leave Code Owners and most-recent-push approval disabled. Require resolved conversations, disallow bypass including administrators, and block force pushes and deletion. Other existing rules should remain in effect.
4. Enable squash merging and GitHub **Allow auto-merge**. The workflow verifies both settings and branch protection before arming native auto-merge for the evaluated SHA. Test a normal task PR and a sensitive one. Verify both can auto-merge on passing checks, a new commit invalidates old evidence, and a failed or missing check blocks merging. Capture the PR links, reviewed SHA, source of each check, and final merge state.

The Stop hook publishes the scoped PR. The protected workflow handles merging after it reads the two required status sources and the protection policy. A PR label cannot waive review or CI. Keep Task 346 open until a posted review status and a protected automatic merge have been observed.

---
name: register-task-issue
description: Register or recover the GitHub Issue linked to a newly created quant_backtest Task. Use after the task creation workflow saves the task and required ledger entries, or when retrying a failed registration.
---

# Register the Task Issue

1. Run this in the project checkout after the new `tasks/TASK_NNN_*.md` and ledger entries exist. Use the project’s single task-creation coordinator as the publisher. Serialize lookups, creation and receipt recording for the same task. Other role chats leave Issue registration to that publisher. Use `python3 .github/scripts/task_issue.py check-origin "$(git remote get-url origin)" ksngh/quant_backtest` and confirm the linked GitHub repository and permission.
2. If the task already has a receipt, fetch that Issue by number and verify its metadata first. Otherwise find candidates in the target repository across open and closed issues. Search for the task ID in titles and bodies and cross-check recent issues to account for indexing delay. Pass candidate records to `python3 .github/scripts/task_issue.py decide ksngh/quant_backtest tasks/TASK_NNN_NAME.md` on stdin as a JSON array of `number`, `url`, `title` and `body`. Normalize from the connector's web URL. Reuse a match, resolve incomplete metadata on `reconcile`, and report a conflict without creating. This lookup can be restarted without a submission reservation.
3. When no candidate exists and the owner has authorized publication, prepare four reviewed, public-safe, single-line fields named `title`, `goal`, `scope`, and `acceptance`. Pass that JSON object, without the raw task document, to `python3 .github/scripts/task_issue.py draft ksngh/quant_backtest tasks/TASK_NNN_NAME.md`. It returns the title and body with the two standalone metadata lines below. Review both returned values before the submission step. The task path is repository-relative and may be unpublished. Include a file link only after verifying it exists at the linked ref. Leave credentials, local paths, internal context and raw excerpts out of the reviewed fields.

   ```text
   Task ID: NNN
   Task path: tasks/TASK_NNN_NAME.md
   ```

4. Once the reviewed payload is ready to send and the lookup allows creation, run `python3 .github/scripts/task_issue.py reserve ksngh/quant_backtest tasks/TASK_NNN_NAME.md` immediately before calling the connector. The reservation begins the potentially submitted phase. It is stored in the Git common directory shared by this clone's worktrees. A pending or linked marker blocks another create, including while lookup is empty. Resume in the same clone after an interruption.
5. Fetch the resulting Issue if necessary and pass its normalized JSON object to `python3 .github/scripts/task_issue.py record ksngh/quant_backtest tasks/TASK_NNN_NAME.md` on stdin. Report the Issue number and URL. If creation has an unknown outcome, check the remote record before any retry. If searches are inconclusive or unavailable, retain the local task, report that the registration needs reconciliation, and resume from the search. Use `release-rejected` with the same repository and path only when the coordinator can establish that no create was attempted or GitHub definitively rejected it without a write. A failed write or lookup does not authorize a second create.

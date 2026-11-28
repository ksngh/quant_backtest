import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


closeout = load("closeout", ".codex/hooks/task_closeout.py")
merge = load("merge_reviewed", ".github/task-automation/merge_reviewed_pr.py")
HEAD = "a" * 40
BASE = "b" * 40
MERGE = "c" * 40
BRANCH = "codex/task-346-pr-closeout"
TASK = "tasks/TASK_346_PR_CLOSEOUT_REVIEW_AND_AUTO_MERGE.md"
CHANGED = ["docs/guide.md", TASK]


def passing_receipt():
    evidence = {"status": "PASS", "evidence": "Terminal run exited 0"}
    return {
        "task": TASK, "head": HEAD, "base": BASE, "paths": CHANGED.copy(),
        "title": "Enable verified PR closeout", "summary": "Automate closeout",
        "required_checks": [evidence | {"criterion": criterion}
                            for criterion in sorted(closeout.task_criteria((ROOT / TASK).read_text()))],
        "evaluation": {view: evidence.copy() for view in closeout.VIEWS},
        "unchanged": "Trading code.", "self_review": "Checked scope, safety and tests.",
        "safety_notes": "The workflow injects no repo secrets into CI.", "limitations": "None observed.",
        "follow_up": "None.",
    }


class CloseoutTests(unittest.TestCase):
    def test_no_receipt_or_marker_does_not_publish(self):
        event = {"hook_event_name": "Stop", "last_assistant_message": "Here is an explanation."}
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / "receipt.json"
            for exists in (False, True):
                if exists:
                    receipt.write_text(json.dumps(passing_receipt()))
                output = io.StringIO()
                with (
                    patch.object(closeout, "run", side_effect=[directory, str(receipt)]),
                    patch.object(closeout.os, "chdir"),
                    patch.object(closeout, "publish") as publish,
                    patch.object(sys, "argv", ["task_closeout.py"]),
                    patch.object(sys, "stdin", io.StringIO(json.dumps(event))),
                    contextlib.redirect_stdout(output),
                ):
                    closeout.main()
                publish.assert_not_called()
                self.assertEqual(output.getvalue(), "{}\n")

    def test_stop_continuation_does_not_publish(self):
        event = {"hook_event_name": "Stop", "stop_hook_active": True,
                 "last_assistant_message": f"Task PR ready: {HEAD}"}
        with (
            patch.object(closeout, "run", side_effect=[str(ROOT), "receipt.json"]),
            patch.object(closeout.os, "chdir"),
            patch.object(closeout, "publish") as publish,
            patch.object(sys, "argv", ["task_closeout.py"]),
            patch.object(sys, "stdin", io.StringIO(json.dumps(event))),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            closeout.main()
        publish.assert_not_called()

    def test_exact_receipt_consumed(self):
        event = {"hook_event_name": "Stop", "last_assistant_message": f"Task PR ready: {HEAD}"}
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / "receipt.json"
            receipt.write_text(json.dumps(passing_receipt()))
            with (
                patch.object(closeout, "run", side_effect=[directory, str(receipt)]),
                patch.object(closeout.os, "chdir"),
                patch.object(closeout, "context", return_value=(BRANCH, HEAD)),
                patch.object(closeout, "publish", return_value="PR open") as publish,
                patch.object(sys, "argv", ["task_closeout.py"]),
                patch.object(sys, "stdin", io.StringIO(json.dumps(event))),
                contextlib.redirect_stdout(io.StringIO()) as output,
            ):
                closeout.main()
            publish.assert_called_once_with(passing_receipt(), BRANCH, HEAD)
            self.assertFalse(receipt.exists())
            self.assertEqual(json.loads(output.getvalue()), {"systemMessage": "PR open"})

    def test_worktree_with_untracked_files_is_held(self):
        remote = f"https://github.com/{closeout.REPO}.git"
        with patch.object(closeout, "run", side_effect=[remote, remote, "?? spare.csv"]):
            with self.assertRaisesRegex(closeout.Hold, "untracked"):
                closeout.context()

    def test_receipt_must_match_head_paths_history_and_checks(self):
        with (
            patch.object(closeout, "run", side_effect=lambda *args: (
                "Task 346: Verify" if "--format=%s" in args else "\0".join(CHANGED) if args[1] == "log" else ""
            )),
            patch.object(closeout, "paths", return_value=set(CHANGED)),
        ):
            closeout.validate(passing_receipt(), BRANCH, HEAD)
            for new_values in (
                {"head": BASE}, {"paths": CHANGED[:-1]},
                {"required_checks": passing_receipt()["required_checks"][:-1]},
                {"required_checks": [{"status": "UNVERIFIED", "evidence": "Suite unavailable"}]},
            ):
                with self.subTest(new_values=new_values), self.assertRaises(closeout.Hold):
                    closeout.validate(passing_receipt() | new_values, BRANCH, HEAD)
            with self.assertRaises(closeout.Hold):
                closeout.validate(passing_receipt(), "codex/task-999-example", HEAD)

    def test_create_then_reuse_pr(self):
        repo = {"default_branch": "master", "allow_auto_merge": True, "allow_squash_merge": True}
        pr = {"head": {"sha": HEAD}, "base": {"ref": "master"}, "state": "open",
              "number": 346, "html_url": "https://github.com/ksngh/quant_backtest/pull/346",
              "body": closeout.pr_body(passing_receipt())}
        replies = {
            "branches/master": {"commit": {"sha": BASE}},
            "pulls/346": pr,
        }
        with (
            patch.object(closeout, "validate"),
            patch.object(closeout, "bind_pr", return_value=HEAD),
            patch.object(closeout, "api", side_effect=lambda path, *args: (
                ([] if "-X" in args else pr) if path == "pulls" else replies[path])),
            patch.object(closeout, "run", return_value=json.dumps(repo)) as command,
        ):
            self.assertIn("Task CI runs in GitHub", closeout.publish(passing_receipt(), BRANCH, HEAD))
        self.assertTrue(any(call.args[:2] == ("git", "push") for call in command.call_args_list))
        with (
            patch.object(closeout, "validate"),
            patch.object(closeout, "bind_pr", return_value=HEAD),
            patch.object(closeout, "api", side_effect=lambda path, *args: [pr] if path == "pulls" else replies[path]),
            patch.object(closeout, "run", return_value=json.dumps(repo)) as command,
        ):
            self.assertIn("Task CI runs in GitHub", closeout.publish(passing_receipt(), BRANCH, HEAD))
        self.assertFalse(any(call.args[:2] == ("git", "push") for call in command.call_args_list))
        self.assertFalse(any(call.args[:3] == ("gh", "pr", "merge") for call in command.call_args_list))

    def test_binding_creates_and_pushes_a_tree_preserving_commit_once(self):
        ref = f"refs/heads/{BRANCH}"
        pr = {"number": 182, "head": {"sha": HEAD}}
        with (
            patch.object(closeout, "binding", return_value=""),
            patch.object(closeout, "run", side_effect=[BASE, MERGE, "", ""]) as command,
        ):
            self.assertEqual(closeout.bind_pr(pr, HEAD, BASE, ref), MERGE)
            self.assertIn(("git", "commit-tree", BASE, "-p", HEAD, "-m",
                           "Bind verified task tree to PR #182", "-m", f"Task-PR: 182\nTask-CI-Base: {BASE}"),
                          [call.args for call in command.call_args_list])
            self.assertEqual(command.call_args_list[-1].args, ("git", "update-ref", "HEAD", MERGE, HEAD))
        with (
            patch.object(closeout, "binding", side_effect=["", "182"]),
            patch.object(closeout, "ci_base_binding", return_value=BASE),
            patch.object(closeout, "same_tree_child", return_value=True),
            patch.object(closeout, "run") as command,
        ):
            self.assertEqual(closeout.bind_pr(pr | {"head": {"sha": MERGE}}, HEAD, BASE, ref), MERGE)
            self.assertFalse(any(call.args[:2] == ("git", "push") for call in command.call_args_list))

    def test_retry_repairs_old_body_at_current_head_and_preserves_manual_notes(self):
        old = closeout.pr_body(passing_receipt() | {"head": BASE})
        body = "Maintainer note.\n\n" + old
        pr = {"head": {"sha": HEAD}, "base": {"ref": "master"}, "state": "open",
              "number": 346, "html_url": "https://github.com/ksngh/quant_backtest/pull/346", "body": body}
        with (
            patch.object(closeout, "validate"),
            patch.object(closeout, "bind_pr", return_value=HEAD),
            patch.object(closeout, "api", side_effect=[
                [pr], {"commit": {"sha": BASE}}, pr
            ]) as api,
            patch.object(closeout, "run", return_value=json.dumps({"default_branch": "master"})) as command,
        ):
            self.assertIn("Task CI runs in GitHub", closeout.publish(passing_receipt(), BRANCH, HEAD))
        args = api.call_args_list[2].args
        self.assertEqual(args[:3], ("pulls/346", "-X", "PATCH"))
        self.assertIn(f"Verification at `{HEAD}`", args[-1])
        self.assertNotIn(f"Verification at `{BASE}`", args[-1])
        self.assertIn("Maintainer note.", args[-1])
        self.assertFalse(any(call.args[:2] == ("git", "push") for call in command.call_args_list))

    def test_secret_scan_failure_prevents_push(self):
        def command(*args):
            if args[0] == "gitleaks":
                raise closeout.Hold("scanner rejected work")
            return json.dumps({"default_branch": "master"})

        with (
            patch.object(closeout, "validate"),
            patch.object(closeout, "api", side_effect=[[], {"commit": {"sha": BASE}}]),
            patch.object(closeout, "run", side_effect=command) as run,
        ):
            with self.assertRaisesRegex(closeout.Hold, "scanner rejected"):
                closeout.publish(passing_receipt(), BRANCH, HEAD)
        self.assertFalse(any(call.args[:2] == ("git", "push") for call in run.call_args_list))

    def test_repeated_closeout_reports_closed_pr_before_checking_base(self):
        pr = {"head": {"sha": HEAD}, "base": {"ref": "master"}, "state": "closed",
              "number": 346, "html_url": "https://github.com/ksngh/quant_backtest/pull/346"}
        with (
            patch.object(closeout, "validate"),
            patch.object(closeout, "api", return_value=[pr]) as api,
            patch.object(closeout, "run", return_value=json.dumps({"default_branch": "master"})),
        ):
            self.assertIn("is closed", closeout.publish(passing_receipt(), BRANCH, HEAD))
            self.assertEqual(api.call_count, 1)


class TaskCITests(unittest.TestCase):
    def test_task_ci_checks_the_exact_merge_without_credentials(self):
        workflow = (ROOT / ".github/workflows/task-ci.yml").read_text()
        self.assertFalse((ROOT / ".github/workflows/task-review.yml").exists())
        tests, publisher = workflow.split("  publish-ci:", 1)
        self.assertIn("pull_request_target:\n    branches: [master]", tests)
        self.assertIn("types: [opened, reopened, synchronize, ready_for_review, edited]", tests)
        self.assertIn("github.event.action != 'edited' || github.event.changes.base", tests)
        self.assertIn("github.event.action == 'edited' && !github.event.changes.base", tests)
        self.assertIn("Task CI metadata edit #{0}", tests)
        self.assertIn("workflow_dispatch:", tests)
        metadata = tests.split('metadata="$(curl -fsS', 1)[1].split('elif [ "$GITHUB_EVENT_NAME"', 1)[0]
        self.assertIn('test "$GITHUB_SHA" = "$PR_BASE"', metadata)
        self.assertIn("permissions: {}", tests)
        self.assertNotIn("${{ secrets.", tests)
        self.assertIn('test "$merge_sha" = "$PR_MERGE"', tests)
        self.assertIn('$(git -C proposed show -s --format=%P FETCH_HEAD)" = "$PR_BASE $PR_HEAD"', tests)
        self.assertIn("ACTIONS_RUNTIME_TOKEN-", tests)
        self.assertIn("suites+=(tests/backtesting)", tests)
        self.assertIn("npm --prefix frontend run typecheck", tests)
        self.assertNotIn("TASK_REVIEW_OPENAI_API_KEY", publisher)
        self.assertNotIn("permission-pull-requests: write", publisher)
        self.assertNotIn("checkout", publisher)
        self.assertIn("github.event_name == 'pull_request_target'", publisher)
        self.assertIn(".merge_commit_sha == $merge", publisher)
        self.assertIn('test "$GITHUB_SHA" = "$PR_BASE"', publisher)
        self.assertIn("needs.task-ci.outputs.base_binding == needs.task-ci.outputs.base", publisher)
        self.assertIn('test -z "$BASE_BINDING" || test "$BASE_BINDING" = "$PR_BASE"', publisher)
        self.assertIn("-f context=task-346/ci", publisher)
        self.assertIn('publish_status "$MERGE_SHA"', publisher)
        self.assertIn('if [ "$BASE_BINDING" = "$PR_BASE" ]; then', publisher)
        self.assertIn('publish_status "$PR_HEAD"', publisher)

    def test_secret_check_preserves_history_and_the_scanner_pin(self):
        workflow = (ROOT / ".github/workflows/task-ci.yml").read_text()
        self.assertIn("git -C proposed log --format= --name-only --no-renames --diff-merges=separate -z", workflow)
        self.assertIn('startswith(b".env")', workflow)
        self.assertIn("ghcr.io/gitleaks/gitleaks:v8.30.1@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f", workflow)
        self.assertIn("docker run --rm --network none --read-only --cap-drop=ALL", workflow)
        self.assertIn("git --redact --no-banner --ignore-gitleaks-allow", workflow)
        self.assertIn('git -C proposed show "$PR_BASE:.github/task-automation/gitleaks.toml"', workflow)
        self.assertIn("--config=/scanner.toml", workflow)

    def test_dispatch_tests_current_tree_when_github_merge_ref_is_stale(self):
        workflow = (ROOT / ".github/workflows/task-ci.yml").read_text()
        checkout = workflow.split("        id: merge_tree", 1)[1].split("        run: |\n", 1)[1]
        checkout = textwrap.dedent(checkout.split("      - name:", 1)[0])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            origin = root / "origin"
            origin.mkdir()

            def git(*args, repo=origin, data=None):
                return subprocess.check_output(
                    ["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
                    input=data, text=True, stderr=subprocess.DEVNULL,
                ).strip()

            git("init", "-b", "master", "-q")
            git("commit", "--allow-empty", "-qm", "old base")
            old_base = git("rev-parse", "HEAD")
            git("switch", "-c", "proposal")
            (origin / "proposal.txt").write_text("proposal")
            git("add", "proposal.txt")
            git("commit", "-qm", "proposal")
            head = git("rev-parse", "HEAD")
            stale_merge = git("commit-tree", "HEAD^{tree}", "-p", old_base, "-p", head, data="old candidate\n")
            git("update-ref", "refs/pull/192/head", head)
            git("update-ref", "refs/pull/192/merge", stale_merge)
            git("switch", "master")
            (origin / "master.txt").write_text("current master")
            git("add", "master.txt")
            git("commit", "-qm", "current base")
            current_base = git("rev-parse", "HEAD")

            curl = root / "curl"
            curl.write_text('#!/bin/bash\nprintf "%s" "$PR_METADATA"\n')
            curl.chmod(0o755)
            outputs = root / "outputs"
            env = dict(os.environ, PATH=f"{root}:{os.environ['PATH']}", GIT_CONFIG_COUNT="1",
                       GIT_CONFIG_KEY_0=f"url.{origin.as_uri()}.insteadOf",
                       GIT_CONFIG_VALUE_0="https://github.com/fixture/project.git",
                       GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_REPOSITORY="fixture/project",
                       GITHUB_API_URL="https://api.github.com", GITHUB_REF="refs/heads/master",
                       GITHUB_SHA=current_base, PR_NUMBER="192", GITHUB_OUTPUT=str(outputs),
                       GITHUB_ENV=str(root / "env"), PR_METADATA=json.dumps(
                           {"state": "open", "base": {"ref": "master", "sha": old_base}, "head": {"sha": head}},
                       ))
            result = subprocess.run(["bash", "-eo", "pipefail"], input=checkout, cwd=root, env=env,
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(git("show", "-s", "--format=%P", "HEAD", repo=root / "proposed"),
                             f"{current_base} {head}")
            self.assertEqual((root / "proposed" / "master.txt").read_text(), "current master")
            self.assertEqual((root / "proposed" / "proposal.txt").read_text(), "proposal")
            self.assertIn("merge_sha=\n", outputs.read_text())

    def test_repository_history_path_list_includes_removed_intermediate_files(self):
        with tempfile.TemporaryDirectory() as directory:
            def git(*args):
                return subprocess.check_output(
                    ["git", "-C", directory, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
                    text=True, stderr=subprocess.DEVNULL,
                ).strip()

            git("init", "-q")
            git("commit", "--allow-empty", "-qm", "base")
            base = git("rev-parse", "HEAD")
            transient = Path(directory) / "transient.txt"
            transient.touch()
            git("add", ".")
            git("commit", "-qm", "add transient")
            transient.unlink()
            fixture = Path(directory) / "updated.txt"
            fixture.touch()
            git("add", "-A")
            git("commit", "-qm", "replace transient")
            committed = git("log", "--format=", "--name-only", "--no-renames", "-z", f"{base}..HEAD")
            self.assertEqual(set(committed.split("\0")) - {""}, {"transient.txt", "updated.txt"})


class ReviewedMergeTests(unittest.TestCase):
    def test_only_a_standalone_app_ci_run_can_authorize_merge(self):
        statuses = [{
            "context": merge.CI_CONTEXT, "state": "success",
            "creator": {"login": merge.CI_APP_LOGIN},
            "target_url": f"https://github.com/{merge.REPO}/actions/runs/123/attempts/1",
        }]
        passing_run = {
            "id": 123, "status": "completed", "event": "workflow_dispatch",
            "run_attempt": 1, "run_started_at": "2026-11-29T01:59:00Z",
            "display_title": "Task CI #197", "conclusion": "success",
        }
        for refreshed, expected in (
            ([], "success"),
            ([passing_run | {"id": 124, "status": "in_progress", "conclusion": None}], None),
            ([passing_run | {"id": 124, "conclusion": "failure"}], "failure"),
            ([passing_run | {"id": 124}], None),
            ([passing_run | {"id": 120, "run_attempt": 2, "run_started_at": "2026-11-29T02:00:00Z",
                             "conclusion": "failure"}], "failure"),
            ([passing_run | {"run_attempt": 2, "run_started_at": "2026-11-29T02:00:00Z"}], None),
            ([passing_run | {"id": 124, "display_title": "Task CI #198"}], "success"),
            ([passing_run | {"id": 124, "display_title": "Task CI metadata edit #197",
                             "event": "pull_request_target", "conclusion": "skipped"}], "success"),
        ):
            with self.subTest(refreshed=refreshed), patch.object(
                merge, "api", side_effect=[[{"workflow_runs": [passing_run, *refreshed]}], statuses],
            ) as api:
                self.assertEqual(merge.standalone_ci_state(197, HEAD, MERGE), expected)
                self.assertEqual(api.call_args_list[0].args, ("actions/workflows/task-ci.yml/runs?per_page=100", "--paginate", "--slurp"))
        unsigned = [statuses[0] | {"creator": {"login": "another-app[bot]"}}]
        with patch.object(merge, "api", side_effect=[[{"workflow_runs": [passing_run]}], unsigned]):
            self.assertIsNone(merge.standalone_ci_state(197, HEAD, MERGE))
        legacy = [statuses[0] | {
            "target_url": f"https://github.com/{merge.REPO}/actions/runs/122",
        }]
        with patch.object(merge, "api", side_effect=[[{"workflow_runs": [passing_run]}], legacy]) as api:
            self.assertIsNone(merge.standalone_ci_state(197, HEAD, MERGE))
            self.assertEqual(api.call_args_list[1].args, (f"commits/{MERGE}/statuses",))

    def test_merge_requires_the_immutable_base_binding(self):
        for trailers in ("", f"Task-CI-Base: {BASE}", f"Task-CI-Base: {HEAD}\nTask-CI-Base: {BASE}"):
            with self.subTest(trailers=trailers), patch.object(
                merge, "api", return_value={"message": f"Summary\n\n{trailers}"},
            ):
                if trailers == f"Task-CI-Base: {BASE}":
                    merge.require_base_binding(HEAD, BASE)
                else:
                    with self.assertRaises(ValueError):
                        merge.require_base_binding(HEAD, BASE)

    def test_merge_uses_current_reviewed_head_and_requires_the_protected_ci(self):
        protected = {
            "required_status_checks": {"strict": True, "checks": [
                {"context": merge.CI_CONTEXT, "app_id": merge.CI_APP_ID},
            ]},
            "required_pull_request_reviews": {
                "required_approving_review_count": 0,
                "require_code_owner_reviews": False,
                "require_last_push_approval": False,
            },
            "enforce_admins": {"enabled": True},
            "required_conversation_resolution": {"enabled": True},
            "allow_force_pushes": {"enabled": False},
            "allow_deletions": {"enabled": False},
        }
        current = {"state": "open", "draft": False, "mergeable": True, "user": {"login": merge.OWNER},
                   "head": {"sha": HEAD, "repo": {"full_name": merge.REPO}},
                   "base": {"ref": "master", "sha": "f" * 40}, "merge_commit_sha": MERGE}
        branch = {"commit": {"sha": BASE}}
        replies = [protected, current, branch, current, branch, protected, current, branch]
        with (
            patch.object(merge, "api", side_effect=replies),
            patch.object(merge, "require_base_binding") as binding,
            patch.object(merge, "standalone_ci_state", side_effect=["pending", "success", "success"]),
            patch.object(merge.time, "sleep") as sleep,
            patch.object(merge.subprocess, "run") as cli,
        ):
            merge.merge_reviewed_pr(197, HEAD, BASE, MERGE)
        binding.assert_called_once_with(HEAD, BASE)
        sleep.assert_called_once_with(15)
        self.assertEqual(cli.call_args.args[0][-2:], ["--match-head-commit", HEAD])
        self.assertNotIn("--auto", cli.call_args.args[0])
        for replies, state in (
            ([protected, current | {"head": {"sha": MERGE}}], None),
            ([protected, current | {"user": {"login": "outside-author"}}], None),
            ([protected, current | {"head": {"sha": HEAD, "repo": {"full_name": "fork/quant_backtest"}}}], None),
            ([protected, current, branch, protected, current | {"base": {"ref": "other-branch", "sha": BASE}}],
             "success"),
            ([protected, current | {"merge_commit_sha": HEAD}], None),
            ([protected, current, {"commit": {"sha": HEAD}}], None),
            ([protected, current, branch, protected, current | {"merge_commit_sha": HEAD}], "success"),
            ([protected, current, branch, protected, current, {"commit": {"sha": HEAD}}], "success"),
            ([protected, current, branch], "pending"),
            ([protected | {"required_status_checks": None}], None),
            ([protected | {"required_conversation_resolution": {"enabled": False}}], None),
            ([protected | {"required_pull_request_reviews":
                protected["required_pull_request_reviews"] | {"require_code_owner_reviews": True}}], None),
            ([protected | {"required_pull_request_reviews":
                protected["required_pull_request_reviews"] | {"require_last_push_approval": True}}], None),
            ([protected, current, branch], "failure"),
            ([protected, current, branch, protected | {"required_status_checks": None}], "success"),
        ):
            with (
                self.subTest(replies=replies),
                patch.object(merge, "api", side_effect=replies),
                patch.object(merge, "require_base_binding"),
                patch.object(merge, "standalone_ci_state", return_value=state),
                patch.object(merge.subprocess, "run") as cli,
            ):
                with self.assertRaises(ValueError):
                    merge.merge_reviewed_pr(197, HEAD, BASE, MERGE, wait_seconds=0)
                cli.assert_not_called()

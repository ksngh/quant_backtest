import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / ".github" / "scripts" / "task_issue.py"
SPEC = importlib.util.spec_from_file_location("task_issue", SCRIPT)
task_issue = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(task_issue)
REPOSITORY = "ksngh/quant_backtest"
TASK = "tasks/TASK_348_ISSUE_REGISTRATION.md"


def issue(number=19, *, title="[Task 348] Issue registration", path=TASK, state="open"):
    return {
        "number": number,
        "url": f"https://github.com/{REPOSITORY}/issues/{number}",
        "title": title,
        "body": f"Task ID: 348\nTask path: {path}\n\nIssue registration fixture.",
        "state": state,
    }


class TaskIssueTests(unittest.TestCase):
    def test_interrupted_reuse_blocks_creation_in_linked_worktree(self):
        for failure in ("missing-local-task", "after-local-write"):
            with self.subTest(failure=failure):
                self.check_interrupted_reuse(failure)

    def check_interrupted_reuse(self, failure):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch) / "root"
            other = Path(scratch) / "other"
            root.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            path = root / TASK
            path.parent.mkdir()
            path.write_text("# Task 348\n")
            subprocess.run(["git", "add", TASK], cwd=root, check=True)
            subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                            "commit", "-qm", "fixture"], cwd=root, check=True)
            subprocess.run(["git", "worktree", "add", "--quiet", "--detach", str(other)], cwd=root, check=True)
            if failure == "missing-local-task":
                path.unlink()
            replace = Path.replace

            def stop_after_replace(source, target):
                replace(source, target)
                raise SystemExit(130)

            saved = Path.cwd()
            try:
                os.chdir(root)
                with (patch.object(sys, "argv", [str(SCRIPT), "record", REPOSITORY, TASK]),
                      patch.object(sys, "stdin", io.StringIO(json.dumps(issue()))),
                      patch.object(sys, "stderr", io.StringIO()) as errors,
                      patch.object(Path, "replace", stop_after_replace),
                      self.assertRaises(SystemExit) as interrupted):
                    task_issue.main()
                self.assertEqual(interrupted.exception.code, 1 if failure == "missing-local-task" else 130)
                if failure == "missing-local-task":
                    self.assertIn("existing task file", errors.getvalue())
            finally:
                os.chdir(saved)
            self.assertNotIn("GitHub Issue", (other / TASK).read_text())
            attempt = subprocess.run([sys.executable, str(SCRIPT), "reserve", REPOSITORY, TASK],
                                     cwd=other, capture_output=True, text=True)
            self.assertNotEqual(attempt.returncode, 0)
            self.assertIn("submission is pending or linked", attempt.stderr)

    def test_incomplete_matching_issue_cannot_authorize_creation(self):
        matching = issue()
        for omitted in ("number", "url"):
            with self.subTest(omitted=omitted):
                incomplete = {key: value for key, value in matching.items() if key != omitted}
                self.assertEqual(task_issue.registration_decision(REPOSITORY, TASK, [incomplete])["action"],
                                 "reconcile")

    def test_pending_reservation_survives_different_temp_directory(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            first, second = root / "first-tmp", root / "second-tmp"
            first.mkdir()
            second.mkdir()
            args = [sys.executable, str(SCRIPT), "reserve", REPOSITORY, TASK]
            self.assertEqual(subprocess.run(args, cwd=root, env=dict(os.environ, TMPDIR=str(first)),
                                            capture_output=True).returncode, 0)
            result = subprocess.run(args, cwd=root, env=dict(os.environ, TMPDIR=str(second)),
                                    capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("submission is pending", result.stderr)

    def test_registration_with_mock_connector(self):
        for scenario in ("success", "pre-create-interruption", "ambiguous", "ambiguous-delayed",
                         "denied", "wrong-origin"):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as scratch:
                root = Path(scratch)
                subprocess.run(["git", "init", "-q"], cwd=root, check=True)
                local_task = root / TASK
                local_task.parent.mkdir()
                private_text = "PRIVATE_FIXTURE_CONTENT that must stay in the task file"
                original = f"# Task 348\n\n{private_text}\n"
                local_task.write_text(original)
                public = {"title": "Issue registration", "goal": "Link the task", "scope": "Issue registration",
                          "acceptance": "A single linked issue"}
                connector = Mock()
                known = []
                def lookup():
                    if scenario == "ambiguous-delayed" and connector.lookup.call_count <= 2:
                        return []
                    return list(known)

                connector.lookup.side_effect = lookup

                def create(payload):
                    if scenario == "denied":
                        raise PermissionError("fixture denied")
                    hosted = {**issue(), **payload}
                    known.append(hosted)
                    if scenario.startswith("ambiguous"):
                        raise TimeoutError("fixture response lost")
                    return hosted

                connector.create.side_effect = create

                def run(command, data=None):
                    args = ([f"https://github.com/{'other' if scenario == 'wrong-origin' else 'ksngh'}/quant_backtest.git",
                             REPOSITORY] if command == "check-origin" else [REPOSITORY, TASK])
                    return subprocess.run([sys.executable, str(SCRIPT), command, *args], cwd=root,
                                          env=dict(os.environ, TMPDIR=scratch), text=True, capture_output=True,
                                          input=json.dumps(data) if data is not None else None, check=False)

                def register(*, stop_before_create=False):
                    if run("check-origin").returncode:
                        return "wrong-origin"
                    decided = run("decide", connector.lookup())
                    self.assertEqual(decided.returncode, 0, decided.stderr)
                    action = json.loads(decided.stdout)["action"]
                    if action == "reuse":
                        observed = known[0]
                    elif action != "create":
                        return "pending"
                    else:
                        prepared = run("draft", public)
                        self.assertEqual(prepared.returncode, 0, prepared.stderr)
                        if stop_before_create:
                            return "interrupted"
                        reserve = run("reserve")
                        if reserve.returncode:
                            self.assertIn("submission is pending", reserve.stderr)
                            return "pending"
                        try:
                            observed = connector.create(json.loads(prepared.stdout))
                        except TimeoutError:
                            return "pending"
                        except PermissionError:
                            self.assertEqual(run("release-rejected").returncode, 0)
                            return "denied"
                    recorded = run("record", observed)
                    self.assertEqual(recorded.returncode, 0, recorded.stderr)
                    return "linked"

                if scenario == "pre-create-interruption":
                    self.assertEqual(register(stop_before_create=True), "interrupted")
                    connector.create.assert_not_called()
                    self.assertEqual(local_task.read_text(), original)
                    self.assertFalse((root / ".git/task-issue-submissions").exists())
                self.assertEqual(register(), {"success": "linked", "pre-create-interruption": "linked",
                                              "ambiguous": "pending", "ambiguous-delayed": "pending",
                                              "denied": "denied", "wrong-origin": "wrong-origin"}[scenario])
                if scenario not in ("success", "pre-create-interruption"):
                    self.assertEqual(local_task.read_text(), original)
                if scenario == "ambiguous-delayed":
                    self.assertEqual(register(), "pending")
                    self.assertEqual(local_task.read_text(), original)
                    connector.create.assert_called_once()
                if scenario in ("success", "pre-create-interruption", "ambiguous", "ambiguous-delayed"):
                    self.assertEqual(register(), "linked")
                    self.assertEqual(len(known), 1)
                    self.assertEqual(local_task.read_text().count("https://github.com/"), 1)
                    self.assertIn(private_text, local_task.read_text())
                    connector.lookup.side_effect = lambda: []
                    self.assertEqual(register(), "pending")
                if scenario == "wrong-origin":
                    connector.lookup.assert_not_called()
                    connector.create.assert_not_called()
                else:
                    connector.create.assert_called_once()
                    payload = connector.create.call_args.args[0]
                    self.assertNotIn(private_text, json.dumps(payload))
                    self.assertEqual(task_issue.validate_issue(payload["title"], payload["body"])[0], "pass")

    def test_new_closed_and_duplicate_issue_decisions(self):
        self.assertEqual(task_issue.registration_decision(REPOSITORY, TASK, []), {"action": "create"})
        existing = issue(state="closed")
        self.assertEqual(
            task_issue.registration_decision(REPOSITORY, TASK, [existing, existing]),
            {"action": "reuse", "number": 19, "url": existing["url"]},
        )
        self.assertEqual(
            task_issue.registration_decision(REPOSITORY, TASK, [existing, issue(20)]),
            {"action": "conflict", "numbers": [19, 20]},
        )

    def test_collisions_and_other_repositories(self):
        wrong_path = issue(path="tasks/TASK_348_OTHER.md")
        self.assertEqual(
            task_issue.registration_decision(REPOSITORY, TASK, [wrong_path])["action"], "conflict"
        )
        other_repo = dict(issue(), url="https://github.com/other/quant_backtest/issues/19")
        self.assertEqual(
            task_issue.registration_decision(REPOSITORY, TASK, [other_repo])["action"], "create"
        )
        for origin in ("https://github.com/ksngh/quant_backtest.git", "git@github.com:ksngh/quant_backtest"):
            self.assertEqual(task_issue.normalized_repository(origin), REPOSITORY)
        with self.assertRaises(ValueError):
            task_issue.normalized_repository("https://credential@github.com/ksngh/quant_backtest.git")

    def test_empty_and_repeated_metadata_fail_closed(self):
        original = issue()
        for field in ("Task ID", "Task path"):
            with self.subTest(field=field):
                invalid = original["body"] + f"\n{field}:\n"
                self.assertEqual(task_issue.validate_issue(original["title"], invalid)[0], "fail")
        ambiguous = dict(original, title="Ambiguous Issue", body=f"Task ID: 349\nTask ID: 348\nTask path: {TASK}")
        self.assertEqual(task_issue.registration_decision(REPOSITORY, TASK, [ambiguous]),
                         {"action": "conflict", "numbers": [19]})
        for title in ("[Task 348]", "[task348] Missing separator", "[Task 348",
                      "[Task\u00a0348] Nonbreaking space", "[ Task: ３４８] Formatted ID"):
            with self.subTest(title=title):
                malformed = dict(original, title=title, body="")
                self.assertEqual(task_issue.registration_decision(REPOSITORY, TASK, [malformed]),
                                 {"action": "conflict", "numbers": [19]})
        different_task = dict(original, title="[Task 3489]", body="")
        self.assertEqual(task_issue.registration_decision(REPOSITORY, TASK, [different_task]), {"action": "create"})
        path_only = dict(original, title="Legacy registration", body=f"Task path: {TASK}")
        self.assertEqual(task_issue.registration_decision(REPOSITORY, TASK, [path_only]),
                         {"action": "conflict", "numbers": [19]})

    def test_unknown_submission_recovers_existing_issue_before_new_create(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            local_task = root / TASK
            local_task.parent.mkdir()
            original = "# Task 348 — Example\n\n# Goal\n"
            local_task.write_text(original)
            reservation = task_issue.reservation_path(root / "state", REPOSITORY, TASK)
            task_issue.reserve_submission(reservation)
            with self.assertRaisesRegex(ValueError, "submission is pending"):
                task_issue.reserve_submission(reservation)
            self.assertEqual(local_task.read_text(), original)
            hosted_issue = issue()
            self.assertEqual(task_issue.registration_decision(REPOSITORY, TASK, [hosted_issue])["action"], "reuse")
            self.assertTrue(task_issue.record_receipt(root, TASK, REPOSITORY, hosted_issue))
            self.assertFalse(task_issue.record_receipt(root, TASK, REPOSITORY, hosted_issue))
            self.assertEqual(local_task.read_text().count("https://github.com/"), 1)
            with self.assertRaisesRegex(ValueError, "receipt differs"):
                task_issue.record_receipt(root, TASK, REPOSITORY, issue(20))

    def test_rejected_creation_releases_reservation_without_touching_task(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            local_task = root / TASK
            local_task.parent.mkdir()
            local_task.write_text("# Task 348\n")
            environment = dict(os.environ, TMPDIR=scratch)
            for command in ("reserve", "release-rejected", "reserve"):
                result = subprocess.run(
                    [sys.executable, str(SCRIPT), command, REPOSITORY, TASK],
                    cwd=root,
                    env=environment,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(local_task.read_text(), "# Task 348\n")

    def test_unsafe_path_or_mismatched_receipt_is_rejected(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            with self.assertRaisesRegex(ValueError, "Invalid repository or task path"):
                task_issue.record_receipt(root, "tasks/../TASK_348_UNSAFE.md", REPOSITORY, issue())
            with self.assertRaisesRegex(ValueError, "existing task file"):
                task_issue.record_receipt(root, TASK, REPOSITORY, issue())

    def test_opened_event_entrypoint_and_summary(self):
        command_text = '$(echo injected)\n::warning::untrusted annotation'
        cases = (
            ("PASS", 0, issue()),
            ("FAIL", 1, issue(path="tasks/TASK_349_MISMATCH.md")),
            ("SKIP", 0, issue(title="General issue")),
            ("SKIP", 0, issue(title="[Taskmaster] UI bug")),
            ("FAIL", 1, issue(title="[Task348] Missing separator")),
            ("FAIL", 1, dict(issue(), body="Task ID: 348\nTask ID: 349\nTask path: " + TASK)),
        )
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            event_path = root / "event.json"
            summary_path = root / "summary.md"
            for verdict, code, payload in cases:
                with self.subTest(verdict=verdict, payload=payload):
                    payload["body"] += "\n" + command_text
                    event_path.write_text(json.dumps({"action": "opened", "issue": payload}))
                    summary_path.write_text("")
                    result = subprocess.run(
                        [sys.executable, str(SCRIPT), "check-event", str(event_path)],
                        env=dict(os.environ, GITHUB_STEP_SUMMARY=str(summary_path)),
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(result.returncode, code, result.stderr)
                    summary = summary_path.read_text()
                    self.assertIn(f"Issue #19 · **{verdict}**", summary)
                    self.assertNotIn(command_text, result.stdout + summary)


if __name__ == "__main__":
    unittest.main()

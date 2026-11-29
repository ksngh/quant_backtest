import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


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

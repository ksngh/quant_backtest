"""Validate the shared Task Issue format and reconcile registration receipts."""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path


TITLE = re.compile(r"\[Task ([0-9]{3,})\] (\S[^\r\n]*)")
TASK_MARKER = re.compile(r"\[\s*task(?=\W|[0-9]|$)", re.IGNORECASE)
TITLE_TASK_ID = re.compile(r"\[\s*task[\s:-]*([0-9]{3,})(?![0-9])", re.IGNORECASE)
TASK_PATH = re.compile(r"tasks/TASK_([0-9]{3,})_[A-Z0-9_]+\.md")
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
ISSUE_URL = re.compile(r"https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/issues/([0-9]+)")
RECEIPT = re.compile(r"^\*\*GitHub Issue\*\* \[#([0-9]+)\]\((https://[^\s)]+)\)$", re.M)


def metadata_declarations(body, field):
    return re.findall(rf"^{re.escape(field)}:([^\r\n]*)\r?$", body, re.M)


def metadata(body, field):
    declarations = metadata_declarations(body, field)
    if len(declarations) == 1 and declarations[0].startswith(" "):
        return declarations[0][1:]
    return None


def validate_issue(title, body):
    """Return pass, fail or skip and a fixed message safe for the Actions summary."""
    match = TITLE.fullmatch(title)
    if match is None and not TASK_MARKER.match(unicodedata.normalize("NFKC", title).lstrip()):
        return "skip", "Issue is outside the Task title convention."
    if match is None:
        return "fail", "Task title must use the [Task NNN] title format."
    path = TASK_PATH.fullmatch(metadata(body, "Task path") or "")
    if metadata(body, "Task ID") != match[1] or path is None or path[1] != match[1]:
        return "fail", "Title, Task ID and Task path must identify the same task."
    return "pass", "Task ID and relative task path agree."


def normalized_repository(remote):
    match = re.fullmatch(
        r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
        r"([\w.-]+/[\w.-]+?)(?:\.git)?/?",
        remote.strip(),
        re.ASCII,
    )
    if match is None:
        raise ValueError("Expected a GitHub origin without embedded credentials.")
    return match[1].lower()


def registration_decision(repository, task_path, issues):
    """Use exact IDs to decide whether to create, reuse or report a collision."""
    path_match = TASK_PATH.fullmatch(task_path)
    if not REPOSITORY.fullmatch(repository) or path_match is None:
        raise ValueError("Invalid repository or task path.")
    task_id = path_match[1]
    candidates = {}
    incomplete = False
    for issue in issues:
        number = issue.get("number")
        url = issue.get("url")
        parsed_url = ISSUE_URL.fullmatch(url) if isinstance(url, str) else None
        if parsed_url and parsed_url[1].lower() != repository.lower():
            continue
        title = issue.get("title") or ""
        body = issue.get("body") or ""
        title_match = TITLE_TASK_ID.match(unicodedata.normalize("NFKC", title).lstrip())
        declared_ids = {value.strip() for value in metadata_declarations(body, "Task ID")}
        for value in metadata_declarations(body, "Task path"):
            declared_path = TASK_PATH.fullmatch(value.strip())
            if declared_path:
                declared_ids.add(declared_path[1])
        if (not title_match or title_match[1] != task_id) and task_id not in declared_ids:
            continue
        if type(number) is not int or number < 1 or url != f"https://github.com/{repository}/issues/{number}":
            incomplete = True
        else:
            candidates[number] = (title, body, url)
    if incomplete:
        return {"action": "reconcile", "reason": "A matching Issue has an incomplete number or web URL."}
    if not candidates:
        return {"action": "create"}
    if len(candidates) != 1:
        return {"action": "conflict", "numbers": sorted(candidates)}
    number, (title, body, url) = next(iter(candidates.items()))
    if validate_issue(title, body)[0] != "pass" or metadata(body, "Task path") != task_path:
        return {"action": "conflict", "numbers": [number]}
    return {"action": "reuse", "number": number, "url": url}


def reservation_path(state, repository, task_path):
    match = TASK_PATH.fullmatch(task_path)
    if not REPOSITORY.fullmatch(repository) or match is None or any(
        part in {".", ".."} for part in repository.split("/")
    ):
        raise ValueError("Invalid repository or task path.")
    return state / repository.lower() / match[1]


def submission_state():
    result = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                            text=True, capture_output=True, check=False)
    if result.returncode or not result.stdout.strip():
        raise ValueError("Run Issue registration from the project's Git checkout.")
    return Path(result.stdout.strip()) / "task-issue-submissions"


def publication_draft(task_path, public_summary):
    """Build an Issue from reviewed public fields without opening the local task."""
    path = TASK_PATH.fullmatch(task_path)
    fields = ("title", "goal", "scope", "acceptance")
    if path is None or not isinstance(public_summary, dict) or set(public_summary) != set(fields):
        raise ValueError("Expected a task path and reviewed title, goal, scope and acceptance.")
    lines = {}
    for field in fields:
        value = public_summary[field]
        if not isinstance(value, str) or not value.strip() or value.splitlines() != [value]:
            raise ValueError("Each reviewed public field must be one nonempty line.")
        lines[field] = value.strip()
    task_id = path[1]
    return {
        "title": f"[Task {task_id}] {lines['title']}",
        "body": f"Task ID: {task_id}\nTask path: {task_path}\n\n"
                f"Goal: {lines['goal']}\nScope: {lines['scope']}\nAcceptance: {lines['acceptance']}",
    }


def reserve_submission(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8"):
            pass
    except FileExistsError as exc:
        raise ValueError("A submission is pending or linked. Reconcile GitHub before creating another issue.") from exc


def record_receipt(root, task_path, repository, issue, *, reservation=None):
    decision = registration_decision(repository, task_path, [issue])
    if decision["action"] != "reuse":
        raise ValueError("The issue receipt does not match this task.")
    if reservation is not None:
        # The verified remote Issue blocks creates even if this worktree cannot save its receipt.
        reservation.parent.mkdir(parents=True, exist_ok=True)
        reservation.write_text("linked\n", encoding="utf-8")
    path = root / task_path
    if path.resolve() != root.resolve() / task_path or not path.is_file():
        raise ValueError("Expected an existing task file inside this checkout.")
    source = path.read_text(encoding="utf-8")
    number, url = decision["number"], decision["url"]
    receipts = RECEIPT.findall(source)
    already_linked = receipts == [(str(number), url)]
    if not already_linked and (receipts or re.search(r"^\*\*GitHub Issue\*\*", source, re.M)):
        raise ValueError("Existing GitHub Issue receipt differs. Inspect it before changing it.")
    title, newline, rest = source.partition("\n")
    if not newline or not title.startswith("# "):
        raise ValueError("Expected a Markdown task heading.")
    if already_linked:
        return False
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        updated = Path(handle.name)
        try:
            handle.write(f"{title}\n\n**GitHub Issue** [#{number}]({url})\n{rest}")
            handle.flush()
            updated.chmod(path.stat().st_mode & 0o777)
            updated.replace(path)
        finally:
            updated.unlink(missing_ok=True)
    return True


def check_event(event_path, summary_path):
    event = json.loads(event_path.read_text(encoding="utf-8"))
    issue = event.get("issue", {})
    number = issue.get("number")
    if event.get("action") != "opened" or type(number) is not int or number < 1:
        return 0
    status, explanation = validate_issue(issue.get("title") or "", issue.get("body") or "")
    summary = f"## Task Issue registration\n\nIssue #{number} · **{status.upper()}**\n\n{explanation}\n"
    print(summary)
    if summary_path:
        with Path(summary_path).open("a", encoding="utf-8") as handle:
            handle.write(summary)
    return int(status == "fail")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check-event")
    check.add_argument("event_path", type=Path)
    target = commands.add_parser("check-origin")
    target.add_argument("remote")
    target.add_argument("repository")
    for name in ("decide", "draft", "record", "reserve", "release-rejected"):
        command = commands.add_parser(name)
        command.add_argument("repository")
        command.add_argument("task_path")
    options = parser.parse_args()
    try:
        if options.command == "check-event":
            return check_event(options.event_path, os.getenv("GITHUB_STEP_SUMMARY"))
        if options.command == "check-origin":
            return int(normalized_repository(options.remote) != options.repository.lower())
        if options.command in ("decide", "draft"):
            payload = json.load(sys.stdin)
            result = (registration_decision(options.repository, options.task_path, payload)
                      if options.command == "decide" else publication_draft(options.task_path, payload))
            print(json.dumps(result, ensure_ascii=False))
            return 0
        reservation = reservation_path(submission_state(), options.repository, options.task_path)
        if options.command == "reserve":
            reserve_submission(reservation)
            return 0
        if options.command == "release-rejected":
            if reservation.is_file():
                if reservation.read_text(encoding="utf-8") == "linked\n":
                    raise ValueError("A linked submission must be reconciled through its existing Issue.")
                reservation.unlink()
            return 0
        record_receipt(Path.cwd(), options.task_path, options.repository, json.load(sys.stdin),
                       reservation=reservation)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

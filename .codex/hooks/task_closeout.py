"""Publish explicitly verified task commits when Codex stops."""
import fcntl
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote

REPO = "ksngh/quant_backtest"
VIEWS = ("Outcome", "Process", "Style", "Efficiency")
EVIDENCE_START = "<!-- task-closeout:verification -->"
EVIDENCE_END = "<!-- task-closeout:end -->"
SHA = re.compile(r"[a-f0-9]{40}")


class Hold(Exception):
    """A condition prevents publishing or arming automatic merge."""


def run(*args):
    try:
        result = subprocess.run(args, check=True, text=True, capture_output=True, timeout=25)
        return result.stdout.rstrip("\n")
    except (OSError, subprocess.SubprocessError) as exc:
        # Subprocess output can contain provider diagnostics with sensitive data.
        action = " ".join(args[:2])
        raise Hold(f"{action} failed. Check the local tool and its authentication.") from exc


def api(path, *args):
    return json.loads(run("gh", "api", f"repos/{REPO}/{path}", *args))


def paths(base, head):
    return set(run("git", "diff", "--name-only", "--no-renames", "-z", base, head).split("\0")) - {""}


def context():
    repo_url = run("git", "remote", "get-url", "origin")
    push_url = run("git", "remote", "get-url", "--push", "origin")
    allowed = {f"https://github.com/{REPO}.git", f"git@github.com:{REPO}.git"}
    if repo_url not in allowed or push_url not in allowed:
        raise Hold(f"origin must point to {REPO} for fetch and push.")
    if run("git", "status", "--porcelain=v1", "--untracked-files=all"):
        raise Hold("The worktree has staged, unstaged, or untracked files. Isolate and commit task files first.")
    branch = run("git", "branch", "--show-current")
    if not re.fullmatch(r"codex/task-[0-9]+-[a-z0-9-]+", branch):
        raise Hold("Use an isolated codex/task-<number>-<slug> branch.")
    return branch, run("git", "rev-parse", "HEAD")


def has_evidence(item, statuses):
    return isinstance(item, dict) and item.get("status") in statuses and bool(
        isinstance(item.get("evidence"), str) and item["evidence"].strip()
    )


def task_criteria(task_text):
    required = {"Acceptance Criteria", "Required Tests", "Verification"}
    criteria = set()
    section = ""
    for line in task_text.splitlines():
        line = line.strip()
        if line.startswith("# "):
            section = line[2:]
        elif section in required and line and not line.startswith(("##", "```")) and line != "Default:":
            criteria.add(line.removeprefix("- ").removeprefix("[ ] ").removeprefix("[x] "))
    if not criteria:
        raise Hold("The task document must define its mandatory acceptance and verification criteria.")
    return criteria


def binding(head):
    return run("git", "show", "-s", "--format=%(trailers:key=Task-PR,valueonly)", head)


def ci_base_binding(head):
    return run("git", "show", "-s", "--format=%(trailers:key=Task-CI-Base,valueonly)", head)


def same_tree_child(candidate, original):
    parent, tree = run("git", "show", "-s", "--format=%P %T", candidate).split()
    return parent == original and tree == run("git", "rev-parse", f"{original}^{{tree}}")


def validate(receipt, branch, head):
    task = receipt.get("task")
    if (
        not isinstance(task, str)
        or not re.fullmatch(r"tasks/(?:TASK_)?[0-9]+_[A-Z0-9_]+\.md", task)
        or not Path(task).is_file()
        or not branch.startswith(f"codex/task-{Path(task).stem.removeprefix('TASK_').split('_')[0]}-")
    ):
        raise Hold("The assigned task document must match the branch number.")
    base = receipt.get("base")
    verified = receipt.get("head")
    if (
        not isinstance(base, str) or not SHA.fullmatch(base) or base == head
        or not isinstance(verified, str) or not SHA.fullmatch(verified)
        or (verified != head and (not binding(head).isdigit() or not same_tree_child(head, verified)))
    ):
        raise Hold("The current commit needs new verification evidence.")
    run("git", "merge-base", "--is-ancestor", base, head)
    if run("git", "rev-list", "--min-parents=2", f"{base}..{head}"):
        raise Hold("Rebase the task commits onto the verified base before publishing.")
    first_subject, *_ = (run("git", "log", "--reverse", "--format=%s", f"{base}..{head}").splitlines() or [""])
    task_number = Path(task).stem.removeprefix("TASK_").split("_")[0]
    if not first_subject.startswith((f"Task {task_number}:", f"[Task {task_number}]")):
        raise Hold("The first proposed commit must identify the assigned task.")
    changed = paths(base, head)
    manifest = receipt.get("paths")
    if not isinstance(manifest, list) or not all(isinstance(path, str) for path in manifest):
        raise Hold("The receipt needs the exact set of approved changed paths.")
    committed_paths = set(run("git", "log", "--format=", "--name-only", "--no-renames",
                              "-z", f"{base}..{head}").split("\0")) - {""}
    if changed != set(manifest) or not changed or not committed_paths <= changed or any(
        Path(path).name.startswith(".env") for path in changed
    ):
        raise Hold("The committed diff must match the approved paths and exclude .env files.")
    checks = receipt.get("required_checks")
    if not isinstance(checks, list) or not all(
        has_evidence(check, {"PASS"}) and isinstance(check.get("criterion"), str)
        for check in checks
    ) or {check["criterion"] for check in checks} != task_criteria(Path(task).read_text()):
        raise Hold("Each required check and acceptance criterion needs passing evidence.")
    evaluation = receipt.get("evaluation")
    if not isinstance(evaluation, dict) or set(evaluation) != set(VIEWS) or not all(
        has_evidence(evaluation[view], {"PASS", "N/A"} if view in {"Outcome", "Process"} else
                     {"PASS", "N/A", "FAIL", "UNVERIFIED"})
        for view in VIEWS
    ) or evaluation["Outcome"]["status"] != "PASS":
        raise Hold("The receipt needs evidence for the four evaluation verdicts.")
    if not all(isinstance(receipt.get(key), str) and receipt[key].strip()
               for key in ("title", "summary", "unchanged", "self_review", "safety_notes", "limitations", "follow_up")):
        raise Hold("The receipt needs the PR summary, self-review and limitations.")


def pr_body(receipt, current=""):
    checks = "\n".join(f"- {item['criterion']} — {item['evidence']}" for item in receipt["required_checks"])
    evaluation = "\n".join(
        f"- {view} — {item['status']}. {item['evidence']}"
        for view, item in receipt["evaluation"].items()
    )
    original = receipt.get("verified_head")
    binding_note = (
        f"The binding commit preserves the exact tree verified at `{original}`.\n\n"
        if original and original != receipt["head"] else ""
    )
    evidence = (
        f"{EVIDENCE_START}\n# Requirement and task\n\n{receipt['task']}\n\n# What changed\n\n{receipt['summary']}\n\n"
        f"# What did not change\n\n{receipt['unchanged']}\n\n"
        f"# Verification at `{receipt['head']}`\n\n{binding_note}{checks}\n\n{evaluation}\n\n"
        f"# Codex self-review\n\n{receipt['self_review']}\n\n"
        f"# Safety notes\n\n{receipt['safety_notes']}\n\n"
        f"# Limitations\n\n{receipt['limitations']}\n\n"
        f"# Follow-up tasks\n\n{receipt['follow_up']}\n{EVIDENCE_END}"
    )
    start, end = current.find(EVIDENCE_START), current.find(EVIDENCE_END)
    if start >= 0 and end >= start:
        return current[:start] + evidence + current[end + len(EVIDENCE_END):]
    return current.rstrip() + "\n\n" + evidence if current.strip() else evidence


def bind_pr(pr, head, base, ref):
    number = str(pr["number"])
    remote = pr["head"]["sha"]
    marker = binding(head)
    if marker and marker != number:
        raise Hold("The current commit is bound to a different PR.")
    bound = head
    if not marker or ci_base_binding(head) != base:
        if remote != head:
            run("git", "fetch", "--no-tags", "origin", ref)
        if (remote != head and binding(remote) == number and ci_base_binding(remote) == base
                and same_tree_child(remote, head)):
            bound = remote
        else:
            tree = run("git", "rev-parse", f"{head}^{{tree}}")
            bound = run("git", "commit-tree", tree, "-p", head,
                        "-m", f"Bind verified task tree to PR #{number}",
                        "-m", f"Task-PR: {number}\nTask-CI-Base: {base}")
    if bound != remote:
        run("git", "push", "origin", f"{bound}:{ref}")
    if bound != head:
        run("git", "update-ref", "HEAD", bound, head)
    return bound


def publish(receipt, branch, head):
    validate(receipt, branch, head)
    repo = json.loads(run("gh", "api", f"repos/{REPO}"))
    default = repo["default_branch"]
    if default != "master":
        raise Hold("The automation is configured for the master default branch.")
    branch_api = f"branches/{quote(default, safe='')}"
    pr_matches = api("pulls", "-X", "GET", "-f", "state=all", "-f", f"head={REPO.split('/')[0]}:{branch}")
    if len(pr_matches) > 1 or (pr_matches and (
        pr_matches[0]["base"]["ref"] != default
    )):
        raise Hold("This branch already has PR history. Use the existing PR or a fresh task branch.")
    pr = pr_matches[0] if pr_matches else None
    if pr and pr["state"] != "open":
        return f"Existing PR {pr['html_url']} is closed. Check its disposition before retrying."
    if api(branch_api)["commit"]["sha"] != receipt["base"]:
        raise Hold("The default branch advanced. Update the task branch and verify again.")
    if pr and pr.get("draft"):
        return f"PR {pr['html_url']} is a draft. Mark it ready when review should begin."
    if not pr or pr["head"]["sha"] != head:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".toml") as config:
            config.write("[extend]\nuseDefault = true\n")
            config.flush()
            run("gitleaks", "git", "--redact", "--no-banner", "--ignore-gitleaks-allow",
                f"--config={config.name}", "--gitleaks-ignore-path=/dev/null",
                f"--log-opts={receipt['base']}..{head}", ".")
    ref = f"refs/heads/{branch}"
    if not pr:
        run("git", "push", "origin", f"{head}:{ref}")
        task_number = Path(receipt["task"]).stem.removeprefix("TASK_").split("_")[0]
        pr = api("pulls", "-f", f"head={branch}", "-f", f"base={default}",
                 "-f", f"title=[Task {task_number}] {receipt['title']}",
                 "-f", f"body={pr_body(receipt)}")
    bound_head = bind_pr(pr, head, receipt["base"], ref)
    # A successful push can precede a failed PR-body update. Retry repairs the body.
    receipt = {**receipt, "head": bound_head, "verified_head": receipt["head"]}
    current_body = pr.get("body") or ""
    desired_body = pr_body(receipt, current_body)
    if desired_body != current_body:
        api(f"pulls/{pr['number']}", "-X", "PATCH", "-f", f"body={desired_body}")
    return f"PR {pr['html_url']}. Task CI runs in GitHub. Review the current revision in Codex before requesting automatic merge."


def main():
    root = run("git", "rev-parse", "--show-toplevel")
    os.chdir(root)
    receipt_path = Path(run("git", "rev-parse", "--git-path", "task-closeout.json"))
    if len(sys.argv) == 3 and sys.argv[1] == "record":
        receipt = json.loads(Path(sys.argv[2]).read_text())
        validate(receipt, *context())
        with receipt_path.with_suffix(".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with tempfile.NamedTemporaryFile(mode="w", dir=receipt_path.parent, delete=False) as output:
                json.dump(receipt, output)
            Path(output.name).replace(receipt_path)
        print(f"To publish this commit with the Stop hook, include the exact line: Task PR ready: {receipt['head']}")
        return
    event = json.load(sys.stdin)
    if event.get("hook_event_name") != "Stop" or event.get("stop_hook_active") or not receipt_path.exists():
        print("{}")
        return
    with receipt_path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        receipt = json.loads(receipt_path.read_text())
        marker = f"Task PR ready: {receipt['head']}"
        if marker not in (event.get("last_assistant_message") or "").splitlines():
            print("{}")
            return
        message = publish(receipt, *context())
        receipt_path.unlink()
    print(json.dumps({"systemMessage": message}))


if __name__ == "__main__":
    try:
        main()
    except (Hold, KeyError, TypeError, ValueError, OSError) as exc:
        if len(sys.argv) > 1:
            sys.exit(str(exc))
        print(json.dumps({"systemMessage": f"Task PR closeout held: {exc}"}))

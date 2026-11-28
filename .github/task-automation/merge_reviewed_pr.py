"""Merge one chat-reviewed head after the current trusted CI check passes."""

import argparse
import json
import re
import subprocess
import time

REPO = "ksngh/quant_backtest"
OWNER = REPO.split("/")[0]
CI_CONTEXT = "task-346/ci"
CI_APP_ID = 5966673
CI_APP_LOGIN = "ksngh-quant-task-review[bot]"


def api(path, *options):
    return json.loads(subprocess.check_output(
        ["gh", "api", f"repos/{REPO}/{path}", *options], text=True, timeout=30,
    ))


def protection_ready(protection):
    checks = protection.get("required_status_checks") or {}
    reviews = protection.get("required_pull_request_reviews")
    return (
        checks.get("strict") is True
        and checks.get("checks") == [{"context": CI_CONTEXT, "app_id": CI_APP_ID}]
        and isinstance(reviews, dict)
        and reviews.get("required_approving_review_count") == 0
        and reviews.get("require_code_owner_reviews") is False
        and reviews.get("require_last_push_approval") is False
        and not any((reviews.get("bypass_pull_request_allowances") or {}).values())
        and (protection.get("enforce_admins") or {}).get("enabled") is True
        and (protection.get("required_conversation_resolution") or {}).get("enabled") is True
        and (protection.get("allow_force_pushes") or {}).get("enabled") is False
        and (protection.get("allow_deletions") or {}).get("enabled") is False
    )


def require_current_candidate(number, reviewed_head, reviewed_base, reviewed_merge):
    pr = api(f"pulls/{number}")
    if (
        pr["state"] != "open" or pr["draft"] or pr["mergeable"] is not True
        or pr["user"]["login"] != OWNER or (pr["head"].get("repo") or {}).get("full_name") != REPO
        or pr["head"]["sha"] != reviewed_head or pr["base"]["ref"] != "master"
        or pr["base"]["sha"] != reviewed_base or pr.get("merge_commit_sha") != reviewed_merge
        or api("branches/master")["commit"]["sha"] != reviewed_base
    ):
        raise ValueError("PR is ineligible or the reviewed candidate changed.")


def require_base_binding(reviewed_head, reviewed_base):
    commit = api(f"git/commits/{reviewed_head}")
    trailers = subprocess.check_output(
        ["git", "interpret-trailers", "--parse"], input=commit["message"], text=True, timeout=10,
    )
    bases = [value.strip() for line in trailers.splitlines()
             for name, _, value in [line.partition(":")] if name.lower() == "task-ci-base"]
    if bases != [reviewed_base]:
        raise ValueError("The reviewed head is not bound to the reviewed CI base.")


def applies_to_run(run, number, reviewed_head):
    return run["display_title"] == f"Task CI #{number}" and (
        run["event"] in {"pull_request_target", "workflow_dispatch"}
        or (number == 197 and run["event"] == "pull_request" and run["head_sha"] == reviewed_head)
    )


def standalone_ci_state(number, reviewed_head, candidate):
    pages = api("actions/workflows/task-ci.yml/runs?per_page=100", "--paginate", "--slurp")
    runs = [run for page in pages for run in page["workflow_runs"] if applies_to_run(run, number, reviewed_head)]
    if not runs or any(run["status"] != "completed" for run in runs):
        return None
    latest = max(runs, key=lambda run: (run["run_started_at"], run["id"]))
    if latest["conclusion"] != "success":
        return "failure"

    # The combined status response omits the creator. Read individual statuses.
    statuses = api(f"commits/{candidate}/statuses")
    ci = next((item for item in statuses if item["context"] == CI_CONTEXT), None)
    if ci is None or (ci.get("creator") or {}).get("login") != CI_APP_LOGIN:
        return None
    target = f"https://github.com/{REPO}/actions/runs/{latest['id']}/attempts/{latest['run_attempt']}"
    if ci.get("target_url") != target:
        return None
    return ci["state"]


def merge_reviewed_pr(number, reviewed_head, reviewed_base, reviewed_merge, *, wait_seconds=1500):
    # GitHub's merge request only matches the head. Limit this path to owner PRs.
    require_base_binding(reviewed_head, reviewed_base)
    if not protection_ready(api("branches/master/protection")):
        raise ValueError("Required CI or branch protections have changed.")

    deadline = time.monotonic() + wait_seconds
    while True:
        require_current_candidate(number, reviewed_head, reviewed_base, reviewed_merge)
        state = standalone_ci_state(number, reviewed_head, reviewed_merge)
        if state == "success":
            break
        if state in {"error", "failure"}:
            raise ValueError("Required CI failed for the reviewed candidate.")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ValueError("Required CI did not finish for the reviewed candidate.")
        time.sleep(min(15, remaining))

    if not protection_ready(api("branches/master/protection")):
        raise ValueError("Required CI or branch protections have changed.")
    if standalone_ci_state(number, reviewed_head, reviewed_merge) != "success":
        raise ValueError("The latest standalone CI result changed before merge.")
    require_current_candidate(number, reviewed_head, reviewed_base, reviewed_merge)
    # GitHub matches the head and enforces the App gate on the current candidate.
    # That App cannot pass a different base for this immutable head.
    subprocess.run(
        ["gh", "pr", "merge", str(number), "--repo", REPO, "--squash", "--match-head-commit", reviewed_head],
        check=True, timeout=60,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pr", type=int)
    parser.add_argument("reviewed_head")
    parser.add_argument("reviewed_base")
    parser.add_argument("reviewed_merge")
    parser.add_argument("--wait-seconds", type=int, default=1500)
    args = parser.parse_args()
    shas = (args.reviewed_head, args.reviewed_base, args.reviewed_merge)
    if args.pr <= 0 or not all(re.fullmatch(r"[a-f0-9]{40}", sha) for sha in shas):
        parser.error("supply a PR number and the full reviewed head, base and test merge SHAs")
    if args.wait_seconds < 0:
        parser.error("wait duration must be nonnegative")
    try:
        merge_reviewed_pr(args.pr, *shas, wait_seconds=args.wait_seconds)
    except ValueError as error:
        parser.exit(1, f"{error}\n")
    except (OSError, KeyError, TypeError, subprocess.SubprocessError):
        parser.exit(1, "Unable to merge the reviewed revision with the required CI and branch protections.\n")


if __name__ == "__main__":
    main()

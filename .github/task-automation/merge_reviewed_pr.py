"""Merge one chat-reviewed head after the current trusted CI check passes."""

import argparse
import json
import re
import subprocess

REPO = "ksngh/quant_backtest"
CI_CONTEXT = "task-346/ci"
CI_APP_ID = 5966673


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", f"repos/{REPO}/{path}"], text=True))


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


def merge_reviewed_pr(number, reviewed_head):
    pr = api(f"pulls/{number}")
    if (
        pr["state"] != "open" or pr["draft"] or not pr["mergeable"]
        or pr["head"]["sha"] != reviewed_head or pr["base"]["ref"] != "master"
        or pr["base"]["sha"] != api("branches/master")["commit"]["sha"]
    ):
        raise ValueError("PR is ineligible or the reviewed revision changed.")
    candidate = pr.get("merge_commit_sha")
    if not isinstance(candidate, str) or not re.fullmatch(r"[a-f0-9]{40}", candidate):
        raise ValueError("GitHub has no current test merge candidate.")

    if not protection_ready(api("branches/master/protection")):
        raise ValueError("Required CI or branch protections have changed.")
    status = api(f"commits/{candidate}/status")
    ci = next((item for item in status["statuses"] if item["context"] == CI_CONTEXT), None)
    if ci is None or ci["state"] != "success":
        raise ValueError("Required CI has not passed for the current candidate.")

    # GitHub enforces the App source, branch freshness and conversation rules again.
    subprocess.run(
        ["gh", "pr", "merge", str(number), "--repo", REPO, "--squash", "--match-head-commit", reviewed_head],
        check=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pr", type=int)
    parser.add_argument("reviewed_head")
    args = parser.parse_args()
    if args.pr <= 0 or not re.fullmatch(r"[a-f0-9]{40}", args.reviewed_head):
        parser.error("supply a PR number and its full reviewed head SHA")
    try:
        merge_reviewed_pr(args.pr, args.reviewed_head)
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError):
        parser.exit(1, "Unable to merge the reviewed revision with the required CI and branch protections.\n")


if __name__ == "__main__":
    main()

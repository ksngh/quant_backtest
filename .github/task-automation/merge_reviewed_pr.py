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


def require_current_candidate(number, reviewed_head, reviewed_base, reviewed_merge):
    pr = api(f"pulls/{number}")
    if (
        pr["state"] != "open" or pr["draft"] or pr["mergeable"] is not True
        or pr["head"]["sha"] != reviewed_head or pr["base"]["ref"] != "master"
        or pr["base"]["sha"] != reviewed_base or pr.get("merge_commit_sha") != reviewed_merge
        or api("branches/master")["commit"]["sha"] != reviewed_base
    ):
        raise ValueError("PR is ineligible or the reviewed candidate changed.")


def merge_reviewed_pr(number, reviewed_head, reviewed_base, reviewed_merge):
    require_current_candidate(number, reviewed_head, reviewed_base, reviewed_merge)
    if not protection_ready(api("branches/master/protection")):
        raise ValueError("Required CI or branch protections have changed.")
    status = api(f"commits/{reviewed_merge}/status")
    ci = next((item for item in status["statuses"] if item["context"] == CI_CONTEXT), None)
    if ci is None or ci["state"] != "success":
        raise ValueError("Required CI has not passed for the reviewed candidate.")

    require_current_candidate(number, reviewed_head, reviewed_base, reviewed_merge)
    # GitHub enforces the App source, branch freshness and conversation rules again.
    subprocess.run(
        ["gh", "pr", "merge", str(number), "--repo", REPO, "--squash", "--match-head-commit", reviewed_head],
        check=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pr", type=int)
    parser.add_argument("reviewed_head")
    parser.add_argument("reviewed_base")
    parser.add_argument("reviewed_merge")
    args = parser.parse_args()
    shas = (args.reviewed_head, args.reviewed_base, args.reviewed_merge)
    if args.pr <= 0 or not all(re.fullmatch(r"[a-f0-9]{40}", sha) for sha in shas):
        parser.error("supply a PR number and the full reviewed head, base and test merge SHAs")
    try:
        merge_reviewed_pr(args.pr, *shas)
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError):
        parser.exit(1, "Unable to merge the reviewed revision with the required CI and branch protections.\n")


if __name__ == "__main__":
    main()

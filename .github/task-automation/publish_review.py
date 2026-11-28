"""Post the separate reviewer's evidence before publishing the required status."""
import html
import json
import os
from http.client import HTTPException
from pathlib import Path
import sys
from urllib import error, request

from review import ReviewHold, SHA, pr_binding, validate_verdict


def github(path, data=None):
    origin = "https://api.github.com"
    if path == "/graphql":
        url = origin + path
    else:
        url = f"{origin}/repos/{os.environ['GITHUB_REPOSITORY']}" + (f"/{path}" if path else "")
    req = request.Request(url, None if data is None else json.dumps(data).encode(), {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {os.environ['REVIEW_TOKEN']}",
        "Content-Type": "application/json",
    })
    with request.urlopen(req, timeout=30) as response:
        return json.load(response)


def merge_settings():
    repository = os.environ["GITHUB_REPOSITORY"]
    owner, name = repository.split("/", 1)
    response = github("/graphql", {
        "query": """
            query MergeSettings($owner: String!, $name: String!) {
                repository(owner: $owner, name: $name) {
                    nameWithOwner
                    autoMergeAllowed
                    squashMergeAllowed
                }
            }
        """,
        "variables": {"owner": owner, "name": name},
    })
    repo = (response.get("data") or {}).get("repository") or {}
    if response.get("errors") or repo.get("nameWithOwner", "").casefold() != repository.casefold():
        raise ReviewHold("Could not verify the repository merge settings with the dedicated App.")
    return {
        "allow_auto_merge": repo.get("autoMergeAllowed"),
        "allow_squash_merge": repo.get("squashMergeAllowed"),
    }


def safe_to_merge(settings, protection, app_id):
    checks = protection.get("required_status_checks") or {}
    sources = {check["context"]: check.get("app_id") for check in checks.get("checks", [])}
    reviews = protection.get("required_pull_request_reviews")
    return (
        settings.get("allow_auto_merge") is True
        and settings.get("allow_squash_merge") is True
        and checks.get("strict") is True
        and sources.get("task-346/ci") == app_id
        and sources.get("task-346/review") == app_id
        and app_id > 0 and app_id != 15368
        and isinstance(reviews, dict)
        and reviews.get("required_approving_review_count") == 0
        and reviews.get("require_code_owner_reviews") is False
        and not reviews.get("require_last_push_approval")
        and not any((reviews.get("bypass_pull_request_allowances") or {}).values())
        and (protection.get("enforce_admins") or {}).get("enabled") is True
        and (protection.get("required_conversation_resolution") or {}).get("enabled") is True
        and (protection.get("allow_force_pushes") or {}).get("enabled") is False
        and (protection.get("allow_deletions") or {}).get("enabled") is False
    )


def outcome(number, head, base, job_result, record):
    if record:
        try:
            result = validate_verdict(json.loads(record))
            if (
                result["sha"] == head and result["base"] == base and result["number"] == int(number)
                and (result["verdict"] != "PASS" or job_result == "success")
            ):
                return result
        except (ReviewHold, ValueError, KeyError, TypeError):
            pass
    return {
        "verdict": "UNVERIFIED",
        "evidence": ["No complete independent evaluation could be verified for this commit."],
        "findings": ["Open the Task review run to inspect the scan, credentials or review failure."],
    }


def authorized(pr, repo):
    return pr["user"]["id"] == repo["owner"]["id"] and pr["head"]["repo"]["id"] == repo["id"]


def publish(review_number, head, base, job_result, record, ci_result, merge_sha):
    if not SHA.fullmatch(head) or not SHA.fullmatch(base) or not review_number.isdecimal():
        raise ReviewHold("Invalid PR number or commit SHA.")
    pull_path = f"pulls/{review_number}"
    pr = github(pull_path)
    if (
        pr["state"] != "open" or pr["draft"] or pr["head"]["sha"] != head
        or pr["base"]["sha"] != base or pr["base"]["ref"] != "master"
    ):
        print("PR closed, became a draft or advanced before publication.")
        return
    repo = github("")
    if not authorized(pr, repo):
        raise ReviewHold("Only the repository owner's PR from this repository is eligible.")
    commit = github(f"commits/{head}")["commit"]["message"]
    if pr_binding(commit) != review_number:
        raise ReviewHold("The head commit is not bound to this PR. Add its Task-PR trailer.")
    result = outcome(review_number, head, base, job_result, record)
    lines = [f"{result['verdict']} for {head}", "", "Evidence", *result["evidence"]]
    if result["findings"]:
        lines.extend(["", "Findings", *result["findings"]])
    run_url = f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
    details = html.escape("\n".join(lines))
    posted = github(f"{pull_path}/reviews", {
        "commit_id": head,
        "event": "COMMENT",
        "body": f"### Independent task evaluation\n\n<pre>{details}</pre>\n\n[Task review run]({run_url})",
    })
    if posted.get("commit_id") != head or posted.get("state") != "COMMENTED":
        raise ReviewHold("Could not verify the posted PR review for this commit.")
    if not SHA.fullmatch(merge_sha) or pr["merge_commit_sha"] != merge_sha:
        raise ReviewHold("GitHub's current PR merge candidate was not verified by CI.")
    passed = result["verdict"] == "PASS"
    ci_passed = ci_result == "success"
    not_ready = "Required GitHub branch protection or auto-merge is not configured"
    hold_reason = "Enable native auto-merge and require both App statuses and zero approvals on master."
    try:
        protection = github("branches/master/protection")
        protection_ready = safe_to_merge(merge_settings(), protection, int(os.environ["REVIEW_APP_ID"]))
    except (ReviewHold, OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError):
        # Refresh the statuses for this candidate even when its policy cannot be verified.
        protection_ready = False
        not_ready = "Could not verify GitHub branch protection or repository merge settings"
        hold_reason = not_ready + ". Required checks are held."
    github(f"statuses/{merge_sha}", {
        "context": "task-346/ci",
        "state": ("success" if protection_ready else "pending") if ci_passed else "failure",
        "description": not_ready if ci_passed and not protection_ready else f"Protected-base Task CI: {ci_result}",
        "target_url": run_url,
    })
    github(f"statuses/{merge_sha}", {
        "context": "task-346/review",
        "state": ("success" if protection_ready else "pending") if passed else "failure",
        "description": not_ready if passed and not protection_ready else f"Independent task evaluation: {result['verdict']}",
        "target_url": posted["html_url"],
    })
    if not protection_ready:
        raise ReviewHold(hold_reason)
    return passed and ci_passed


if __name__ == "__main__":
    try:
        passed = publish(os.environ["PR_NUMBER"], os.environ["PR_HEAD"], os.environ["PR_BASE"],
                         os.environ["REVIEW_RESULT"], os.environ.get("REVIEW_RECORD", ""),
                         os.environ["CI_RESULT"], os.environ.get("CI_MERGE_SHA", ""))
        if passed:
            with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
                print("passed=true", file=output)
    except ReviewHold as exc:
        sys.exit(str(exc))
    except (error.URLError, ValueError, KeyError, TypeError, OSError):
        sys.exit("Could not verify the required checks or branch protection. Automatic merge is blocked.")

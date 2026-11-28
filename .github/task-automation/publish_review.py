"""Post the separate reviewer's evidence before publishing the required status."""
import html
import json
import os
from pathlib import Path
import sys
from urllib import error, request

from review import ReviewHold, SHA, validate_verdict


def github(path, data=None):
    url = f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/{path}"
    req = request.Request(url, None if data is None else json.dumps(data).encode(), {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {os.environ['REVIEW_TOKEN']}",
        "Content-Type": "application/json",
    })
    with request.urlopen(req, timeout=30) as response:
        return json.load(response)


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


def publish(review_number, head, base, job_result, record, ci_result):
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
    passed = result["verdict"] == "PASS"
    ci_passed = ci_result == "success"
    github(f"statuses/{head}", {
        "context": "task-346/ci",
        "state": "success" if ci_passed else "failure",
        "description": f"Protected-base Task CI: {ci_result}",
        "target_url": run_url,
    })
    github(f"statuses/{head}", {
        "context": "task-346/review",
        "state": "success" if passed else "failure",
        "description": f"Independent task evaluation: {result['verdict']}",
        "target_url": posted["html_url"],
    })
    return passed and ci_passed


if __name__ == "__main__":
    try:
        passed = publish(os.environ["PR_NUMBER"], os.environ["PR_HEAD"], os.environ["PR_BASE"],
                         os.environ["REVIEW_RESULT"], os.environ.get("REVIEW_RECORD", ""), os.environ["CI_RESULT"])
        if passed:
            with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
                print("passed=true", file=output)
    except (ReviewHold, error.URLError, ValueError, KeyError, TypeError, OSError):
        sys.exit("Independent review publication failed. The required status was not marked successful.")

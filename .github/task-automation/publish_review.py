"""Post the separate reviewer's evidence before publishing the required status."""
import html
import json
import os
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


def outcome(head, job_result, record):
    if record:
        try:
            result = validate_verdict(json.loads(record))
            if result["sha"] == head and (result["verdict"] != "PASS" or job_result == "success"):
                return result
        except (ReviewHold, ValueError, KeyError, TypeError):
            pass
    return {
        "verdict": "UNVERIFIED",
        "evidence": ["No complete independent evaluation could be verified for this commit."],
        "findings": ["Open the Task review run to inspect the scan, credentials or review failure."],
    }


def publish(review_number, head, job_result, record):
    if not SHA.fullmatch(head) or not review_number.isdecimal():
        raise ReviewHold("Invalid PR number or commit SHA.")
    pull_path = f"pulls/{review_number}"
    pr = github(pull_path)
    if pr["state"] != "open" or pr["draft"] or pr["head"]["sha"] != head:
        print("PR closed, became a draft or advanced before publication.")
        return
    result = outcome(head, job_result, record)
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
    github(f"statuses/{head}", {
        "context": "task-346/review",
        "state": "success" if passed else "failure",
        "description": f"Independent task evaluation: {result['verdict']}",
        "target_url": posted["html_url"],
    })


if __name__ == "__main__":
    try:
        publish(os.environ["PR_NUMBER"], os.environ["PR_HEAD"],
                os.environ["REVIEW_RESULT"], os.environ.get("REVIEW_RECORD", ""))
    except (ReviewHold, error.URLError, ValueError, KeyError, TypeError, OSError):
        sys.exit("Independent review publication failed. The required status was not marked successful.")

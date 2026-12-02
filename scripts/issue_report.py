#!/usr/bin/env python3
"""A report-only look at issue hygiene, written to the job summary. It changes nothing.

Run nightly by .github/workflows/nightly.yml. It lists:

- tasks closed without story points (what the KPI velocity cannot count),
- open stories whose tasks are all closed (ready to close),
- open tasks that still have no story points.

Tasks name their story in the `### Parent story` field of the issue form. Issues are
told apart by the `[STORY]` / `[TASK]` / `[BUG]` title prefix the forms add.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

from scripts.pr_check import story_points

PARENT = re.compile(r"^#{2,3}\s*Parent story\s*\n+\s*#(\d+)", re.I | re.M)
KIND = re.compile(r"^\s*\[(STORY|TASK|BUG)\]", re.I)
LIMIT = 30  # rows per list; the rest are counted


def kind(issue: dict) -> str | None:
    match = KIND.match(issue.get("title") or "")
    return match.group(1).upper() if match else None


def parent_of(issue: dict) -> int | None:
    match = PARENT.search(issue.get("body") or "")
    return int(match.group(1)) if match else None


def findings(issues: list[dict]) -> dict[str, list[dict]]:
    """Group the problems. Pull requests, and issues closed as not planned, are ignored."""
    issues = [
        i
        for i in issues
        if "pull_request" not in i and i.get("state_reason") != "not_planned"
    ]
    tasks = [i for i in issues if kind(i) == "TASK"]
    children: dict[int, list[dict]] = {}
    for task in tasks:
        if (parent := parent_of(task)) is not None:
            children.setdefault(parent, []).append(task)
    return {
        "closed_unpointed": [
            t
            for t in tasks
            if t["state"] == "closed" and story_points(t.get("body")) is None
        ],
        "stories_ready": [
            i
            for i in issues
            if kind(i) == "STORY"
            and i["state"] == "open"
            and children.get(i["number"])
            and all(c["state"] == "closed" for c in children[i["number"]])
        ],
        "open_unpointed": [
            t
            for t in tasks
            if t["state"] == "open" and story_points(t.get("body")) is None
        ],
    }


def section(title: str, why: str, rows: list[dict], row) -> list[str]:
    lines = [f"#### {title} ({len(rows)})", "", why, ""]
    if not rows:
        return [*lines, "None. ✅", ""]
    lines += [row(i) for i in sorted(rows, key=lambda i: i["number"])[:LIMIT]]
    if len(rows) > LIMIT:
        lines.append(f"- … and {len(rows) - LIMIT} more")
    return [*lines, ""]


def report(issues: list[dict]) -> str:
    found = findings(issues)
    plain = lambda i: f"- #{i['number']} {i['title']}"  # noqa: E731
    lines = ["### Issue hygiene report", "", "Report only: nothing was changed.", ""]
    lines += section(
        "Tasks closed without story points",
        "Closed work the velocity KPI cannot count. Add the points to the closed issue.",
        found["closed_unpointed"],
        plain,
    )
    lines += section(
        "Stories ready to close",
        "Every task naming the story as its parent is closed.",
        found["stories_ready"],
        plain,
    )
    lines += section(
        "Open tasks without story points",
        "Estimate these before the work is done.",
        found["open_unpointed"],
        plain,
    )
    return "\n".join(lines)


def fetch_all(repo: str) -> list[dict]:
    issues, page = [], 1
    while True:
        done = subprocess.run(
            ["gh", "api", f"repos/{repo}/issues?state=all&per_page=100&page={page}"],
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            sys.exit(done.stderr.strip() or "Could not list the issues.")
        batch = json.loads(done.stdout)
        if not batch:
            return issues
        issues += batch
        page += 1


def main() -> int:
    text = report(fetch_all(os.environ["GITHUB_REPOSITORY"]))
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as stream:
            stream.write(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())

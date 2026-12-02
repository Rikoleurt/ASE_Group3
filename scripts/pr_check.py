#!/usr/bin/env python3
"""Warn when a pull request is not linked to exactly one open, pointed issue.

Run by .github/workflows/pr-checks.yml with the PR body and branch in the
environment. It only warns (annotations and the job summary) and always exits 0,
so it never blocks a merge.

An issue counts as linked when the body closes it (`Closes #25`, `Fixes #3`) or the
branch starts with its number (`25-task-formatting-standard`, the repository's
convention). "Pointed" means the issue's `### Story Points` field, filled in by the
issue forms, holds a number.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

CLOSING = re.compile(
    r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s*:?\s+(?:([\w.-]+/[\w.-]+))?#(\d+)",
    re.I,
)
BRANCH = re.compile(r"^(\d+)-")
POINTS = re.compile(r"^#{2,3}\s*Story Points\s*\n+\s*(\S[^\n]*)", re.I | re.M)


def linked_issues(body: str, branch: str, repo: str | None = None) -> list[int]:
    """Issue numbers of this repository that a PR links to.

    Closing keywords in the body count, plus the branch's number. A reference qualified
    with another repository (`Closes other/project#25`) is not an issue here and is ignored.
    """
    found = {
        int(number)
        for owner_repo, number in CLOSING.findall(body or "")
        if not owner_repo or repo is None or owner_repo.lower() == repo.lower()
    }
    if match := BRANCH.match(branch or ""):
        found.add(int(match.group(1)))
    return sorted(found)


def story_points(issue_body: str) -> int | None:
    """The number in an issue's Story Points field, or None if it is empty or not a number."""
    match = POINTS.search(issue_body or "")
    value = match.group(1).strip() if match else ""
    return int(value) if value.isdigit() else None


def problems(links: list[int], fetch) -> list[str]:
    """What is wrong with the PR's links; `fetch(number)` returns the issue as GitHub's API does."""
    if not links:
        return [
            "No linked issue. Add `Closes #N` to the description, or start the branch with the issue number."
        ]
    found = []
    if len(links) > 1:
        found.append(
            "Linked to several issues ("
            + ", ".join(f"#{n}" for n in links)
            + "); one PR per issue is the convention."
        )
    for number in links:
        issue = fetch(number)
        if issue is None:
            found.append(f"#{number} was not found.")
        elif "pull_request" in issue:
            found.append(f"#{number} is a pull request, not an issue.")
        else:
            if issue.get("state") != "open":
                found.append(f"#{number} is {issue.get('state')}, not open.")
            if story_points(issue.get("body") or "") is None:
                found.append(
                    f"#{number} has no story points. Fill in its Story Points field."
                )
    return found


def gh_fetch(repo: str):
    def fetch(number: int) -> dict | None:
        done = subprocess.run(
            ["gh", "api", f"repos/{repo}/issues/{number}"],
            capture_output=True,
            text=True,
            check=False,
        )
        return json.loads(done.stdout) if done.returncode == 0 else None

    return fetch


def main() -> int:
    body, branch = os.environ.get("PR_BODY", ""), os.environ.get("PR_BRANCH", "")
    if os.environ.get("PR_AUTHOR", "").endswith("[bot]"):
        print("Bot pull request; skipped.")
        return 0
    repo = os.environ["GITHUB_REPOSITORY"]
    links = linked_issues(body, branch, repo)
    found = problems(links, gh_fetch(repo))
    lines = ["### PR link check", ""]
    if found:
        lines += [f"- ⚠️ {problem}" for problem in found]
        for problem in found:
            print(f"::warning title=PR link check::{problem}")
    else:
        lines.append(
            f"Linked to {', '.join(f'#{n}' for n in links)}: open and pointed."
        )
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as stream:
            stream.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())

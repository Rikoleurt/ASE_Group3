from scripts import issue_report


def issue(number, title, state="open", points=None, parent=None, **extra):
    body = ""
    if parent:
        body += f"### Parent story\n\n#{parent}\n\n"
    body += f"### Story Points\n\n{points if points else '_No response_'}\n\n### Sprint\n\n_No response_"
    return {"number": number, "title": title, "state": state, "body": body, **extra}


ISSUES = [
    issue(10, "[STORY] Quality", parent=None),
    issue(11, "[TASK] Done and pointed", "closed", 3, parent=10),
    issue(12, "[TASK] Done, no points", "closed", None, parent=10),
    issue(13, "[TASK] Open, no points", "open", None, parent=20),
    issue(14, "[TASK] Open, pointed", "open", 5, parent=20),
    issue(20, "[STORY] Still has open work"),
    issue(30, "[STORY] Finished"),
    issue(31, "[TASK] Part one", "closed", 2, parent=30),
    issue(32, "[TASK] Part two", "closed", 2, parent=30),
    issue(40, "[BUG] Closed bug, no points", "closed"),
    issue(41, "[TASK] Dropped", "closed", None, state_reason="not_planned"),
    issue(42, "[TASK] A pull request", "closed", None, pull_request={}),
    issue(50, "Untitled by the forms", "closed"),
]


def numbers(rows):
    return sorted(i["number"] for i in rows)


def test_kinds_and_parents_come_from_the_form_fields():
    assert issue_report.kind({"title": "[task] lower case"}) == "TASK"
    assert issue_report.kind({"title": "no prefix"}) is None
    assert issue_report.parent_of(issue(1, "[TASK] x", parent=21)) == 21
    assert issue_report.parent_of(issue(1, "[TASK] x")) is None
    assert issue_report.parent_of({"body": None}) is None


def test_findings_group_the_problems_and_skip_noise():
    found = issue_report.findings(ISSUES)
    # Bugs, not-planned issues, pull requests and unprefixed issues are not tasks closed without points.
    assert numbers(found["closed_unpointed"]) == [12]
    assert numbers(found["open_unpointed"]) == [13]
    # A story is ready only when it has tasks and every one is closed (#20 still has open ones).
    assert numbers(found["stories_ready"]) == [10, 30]


def test_a_story_without_tasks_is_not_ready_to_close():
    assert issue_report.findings([issue(1, "[STORY] Alone")])["stories_ready"] == []


def test_report_lists_each_group_and_says_it_changes_nothing():
    text = issue_report.report(ISSUES)
    assert "Report only: nothing was changed." in text
    assert "#### Tasks closed without story points (1)" in text
    assert "- #12 [TASK] Done, no points" in text
    assert "#### Stories ready to close (2)" in text
    assert "- #10 [STORY] Quality" in text
    assert "- #30 [STORY] Finished" in text
    assert "- #13 [TASK] Open, no points" in text


def test_empty_sections_say_so_and_long_ones_are_cut():
    assert "None. ✅" in issue_report.report([])
    many = [issue(n, f"[TASK] t{n}", "open") for n in range(1, issue_report.LIMIT + 6)]
    text = issue_report.report(many)
    assert f"({len(many)})" in text
    assert "- … and 5 more" in text
    assert f"- #{issue_report.LIMIT + 1} " not in text

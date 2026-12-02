from scripts import pr_check

POINTED = (
    "### Task Description\n\nx\n\n### Story Points\n\n5\n\n### Sprint\n\n_No response_"
)
UNPOINTED = "### Story Points\n\n_No response_\n\n### Sprint\n\n_No response_"
OLD_TEMPLATE = (
    "## Story Points\n\nEstimated effort: [To be filled during sprint planning]"
)


def issue(body, state="open", **extra):
    return {"state": state, "body": body, **extra}


def test_closing_keywords_and_the_branch_number_both_link():
    body = "Part of #21.\n\nCloses #25 (and fixes #26, resolves owner/repo#27)"
    assert pr_check.linked_issues(body, "25-task-formatting-standard") == [25, 26, 27]


def test_references_to_other_repositories_are_not_local_issues():
    body = "Closes other/project#25, closes Rikoleurt/ASE_Group3#7, fixes #8"
    assert pr_check.linked_issues(body, "", "Rikoleurt/ASE_Group3") == [7, 8]
    assert (
        pr_check.linked_issues("Closes other/project#25", "", "Rikoleurt/ASE_Group3")
        == []
    )


def test_branch_alone_links_and_unrelated_numbers_do_not():
    assert pr_check.linked_issues("See #99 for context", "66-reader-refinements") == [
        66
    ]
    assert pr_check.linked_issues("", "ci-fix-main") == []
    assert pr_check.linked_issues(None, "") == []


def test_story_points_reads_the_form_field_and_ignores_unfilled_values():
    assert pr_check.story_points(POINTED) == 5
    assert pr_check.story_points("### Story Points\n\n13") == 13
    assert pr_check.story_points(UNPOINTED) is None
    assert pr_check.story_points(OLD_TEMPLATE) is None
    assert pr_check.story_points("") is None


def test_one_open_pointed_issue_is_clean():
    assert pr_check.problems([25], lambda n: issue(POINTED)) == []


def test_no_link_is_reported():
    assert "No linked issue" in pr_check.problems([], lambda n: None)[0]


def test_several_links_closed_unpointed_missing_and_pull_requests_are_reported():
    issues = {
        1: issue(POINTED),
        2: issue(POINTED, state="closed"),
        3: issue(UNPOINTED),
        5: issue(POINTED, pull_request={}),
    }
    found = pr_check.problems([1, 2, 3, 4, 5], issues.get)
    assert "Linked to several issues (#1, #2, #3, #4, #5)" in found[0]
    assert "#2 is closed, not open." in found
    assert "#3 has no story points. Fill in its Story Points field." in found
    assert "#4 was not found." in found
    assert "#5 is a pull request, not an issue." in found
    assert not any(p.startswith("#1 ") for p in found)


def test_main_never_fails_and_skips_bots(monkeypatch, capsys):
    monkeypatch.setenv("PR_AUTHOR", "dependabot[bot]")
    assert pr_check.main() == 0
    assert "skipped" in capsys.readouterr().out
    monkeypatch.setenv("PR_AUTHOR", "someone")
    monkeypatch.setenv("PR_BODY", "")
    monkeypatch.setenv("PR_BRANCH", "no-number")
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    assert pr_check.main() == 0
    assert "::warning title=PR link check::No linked issue" in capsys.readouterr().out

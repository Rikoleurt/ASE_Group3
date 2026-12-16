"""Walk through discussion and edition voting as users do, on real SQL storage."""

import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.app.data_controller.analysis_data_controller import AnalysisDataController
from backend.app.data_controller.user_data_controller import UserDataController
from backend.app.main import app
from backend.tests.test_history import png, result

pytestmark = [
    pytest.mark.mysql,
    pytest.mark.skipif(os.getenv("RUN_MYSQL_TESTS") != "1", reason="Set RUN_MYSQL_TESTS=1"),
]


def login(client, name, index):
    payload = {
        "email": f"{name}-{index}@ase3.com",
        "username": f"vote-{name}-{index}",
        "password": "secret",
    }
    registered = client.post("/users/register", json=payload)
    assert registered.status_code == 201
    logged_in = client.post("/users/login", json=payload)
    assert logged_in.status_code == 200
    client.headers["X-CSRF-Token"] = logged_in.json()["csrf_token"]
    return registered.json()["id"]


def test_votes_add_switch_remove_and_survive_a_reload(monkeypatch):
    monkeypatch.setattr(AnalysisDataController, "analyze", lambda *a, **kw: result())
    name = uuid4().hex
    ids = []
    headers = {"X-Requested-With": "ASE"}
    try:
        with (
            TestClient(app, base_url="https://testserver", headers=headers) as owner,
            TestClient(app, base_url="https://testserver", headers=headers) as other,
            TestClient(app) as visitor,
        ):
            ids = [login(owner, name, 0), login(other, name, 1)]
            analysis = owner.post("/analysis", files={"file": ("t.png", png(), "image/png")})
            shared = owner.post(
                "/community/discussions",
                json={"analysis_id": analysis.json()["analysis_id"], "title": f"Votes {name}"},
            )
            assert shared.status_code == 201
            url = f"/community/discussions/{shared.json()['id']}/vote"
            vote = lambda client, value: client.put(url, json={"value": value})

            assert vote(owner, 1).json() == {"score": 1, "my_vote": 1}
            # Voting the same way again does not count twice.
            assert vote(owner, 1).json() == {"score": 1, "my_vote": 1}
            assert vote(other, 1).json() == {"score": 2, "my_vote": 1}
            # Switching to a downvote moves the score by two, not one.
            assert vote(other, -1).json() == {"score": 0, "my_vote": -1}
            # Pressing the control again (value 0) takes your vote back.
            assert vote(other, 0).json() == {"score": 1, "my_vote": 0}
            assert vote(other, 0).json() == {"score": 1, "my_vote": 0}

            # After a reload the list shows the score and each viewer's own vote comes back.
            listing = owner.get("/community/discussions").json()["items"]
            assert next(i for i in listing if i["id"] == shared.json()["id"])["score"] == 1
            assert owner.get(url).json() == {"score": 1, "my_vote": 1}
            assert other.get(url).json() == {"score": 1, "my_vote": 0}
            assert vote(other, 2).status_code == 422
            assert vote(visitor, 1).status_code in (401, 403)
            assert (
                owner.put("/community/discussions/999999999/vote", json={"value": 1}).status_code
                == 404
            )
    finally:
        cleanup(ids)


def cleanup(ids):
    with UserDataController().connection() as connection:
        cursor = connection.cursor()
        for user_id in ids:
            cursor.execute("DELETE FROM `user` WHERE id = %s", (user_id,))
        cursor.close()


def age(user_ids):
    """Accounts may vote a day after they are made; make these ones a week old."""
    with UserDataController().connection() as connection:
        cursor = connection.cursor()
        for user_id in user_ids:
            cursor.execute(
                "UPDATE `user` SET created_at = NOW(6) - INTERVAL 7 DAY WHERE id = %s", (user_id,)
            )
        cursor.close()


def test_edition_votes_from_a_copy_to_the_accepted_release():
    from backend.app import glyph_index

    try:
        present = glyph_index.tracing_path("HT-13") is not None
    except glyph_index.CorpusMissing:  # no corpus at all, as on CI's backend job
        present = False
    if not present:
        pytest.skip("The corpus is not on this machine.")
    name = uuid4().hex
    ids = []
    headers = {"X-Requested-With": "ASE"}
    try:
        with (
            TestClient(app, base_url="https://testserver", headers=headers) as owner,
            TestClient(app, base_url="https://testserver", headers=dict(headers)) as first,
            TestClient(app, base_url="https://testserver", headers=dict(headers)) as second,
            TestClient(app, base_url="https://testserver", headers=dict(headers)) as newcomer,
            TestClient(app) as visitor,
        ):
            ids = [
                login(client, name, i) for i, client in enumerate((owner, first, second, newcomer))
            ]
            age(ids[:3])

            # The owner copies HT 13, merges it into an edition and releases it twice.
            copy = owner.post("/box-sets", json={"tablet": "HT-13", "start": "scholar"}).json()
            places = owner.get(
                "/tablets/HT-13/compare", params={"v": ["scholar", f"copy:{copy['id']}"]}
            ).json()["clusters"]
            edition = owner.post(
                "/box-sets/merge",
                json={
                    "tablet": "HT-13",
                    "sources": [{"key": "scholar"}, {"key": f"copy:{copy['id']}"}],
                    "picks": ["scholar"] * len(places),
                },
            )
            assert edition.status_code == 201
            releases = [
                owner.post(f"/box-sets/{edition.json()['id']}/releases", json={}).json()["id"]
                for _ in range(2)
            ]
            one, two = releases

            page = visitor.get("/tablets/HT-13/editions").json()
            assert [item["votes"] for item in page["items"]] == [0, 0]
            assert page["voting"] == {"allowed": False, "reason": "Log in to vote."}
            assert page["accepted_release_id"] is None

            vote = lambda client, release: client.put(
                "/tablets/HT-13/vote", json={"release_id": release}
            )
            page = vote(first, one).json()
            assert page["my_vote"] == one and page["accepted_release_id"] == one
            # Changing the vote replaces it instead of adding a second one.
            page = vote(first, two).json()
            assert {i["id"]: i["votes"] for i in page["items"]} == {one: 0, two: 1}
            # A tie goes to the earlier release.
            page = vote(second, one).json()
            assert page["accepted_release_id"] == one
            page = vote(first, two).json()
            assert {i["id"]: i["votes"] for i in page["items"]} == {one: 1, two: 1}
            # Withdrawing leaves the other vote standing.
            page = first.delete("/tablets/HT-13/vote").json()
            assert page["my_vote"] is None and page["accepted_release_id"] == one
            assert {i["id"]: i["votes"] for i in page["items"]} == {one: 1, two: 0}

            # A new account is told why it cannot vote, and its refusal changes nothing.
            refused = vote(newcomer, two)
            assert refused.status_code == 403
            assert refused.json()["detail"] == "New accounts can vote one day after they are made."
            assert vote(first, 999999999).status_code == 404
            counts = visitor.get("/tablets/HT-13/editions").json()["items"]
            assert {i["id"]: i["votes"] for i in counts} == {one: 1, two: 0}
    finally:
        cleanup(ids)

"""Edition releases, votes and the admin override (scholars' workbench, story E).

* An edition's owner (or someone it is shared with at manage) releases it: a snapshot that never
  changes. Releasing opens the edition to everyone for viewing, since releases are for voting.
* Each logged-in account backs at most one release per tablet, and may change or withdraw it.
  Accounts younger than a day may not vote, nor those an admin has removed voting rights from;
  the votes of the latter are kept but not counted while their rights are removed.
* The accepted edition of a tablet is the admin override's release if there is one, otherwise the
  most backed release, the earlier one on a tie. An override needs a reason, which everyone sees.
"""

from collections.abc import Callable

from backend.app import edition_export
from backend.app.data_controller.analysis_data_controller import describe_sign, read_signs
from backend.app.data_controller.box_set_data_controller import BoxSetDataController
from backend.app.data_controller.edition_data_controller import EditionDataController
from backend.app.model.analysis import DetectedSign
from backend.app.model.box_set import Reading
from backend.app.model.edition import (
    EditionVotes,
    Override,
    Release,
    ReleaseSummary,
    TabletEditions,
    Voting,
    VotingRights,
)
from backend.app.model.user import UserPublic
from backend.app.notifications import notify, quote, tablet_name
from backend.app.services.box_sets import access, active_catalogue, build, manual_lines
from backend.app.services.errors import Forbidden, Invalid, NotFound
from backend.app.sharing import level_of


def release_view(row: dict, reading: bool = False) -> Release:
    """A stored release as the API shows it; with `reading`, its signs read in order."""
    release = Release(
        id=row["id"],
        edition_id=row["set_id"],
        number=row["number"],
        tablet=row["tablet_slug"],
        title=row["title"],
        notes=row["notes"],
        owner=row["owner"],
        version=row["version"],
        width=row["width"],
        height=row["height"],
        image_url=f"/tablets/{row['tablet_slug']}/image",
        created_at=row["created_at"],
        boxes=row["boxes"],
        merged_from=row.get("merged_from") or [],
        contributors=row.get("contributors") or [],
    )
    if reading:
        catalogue = active_catalogue()
        signs = [
            DetectedSign(
                id=box.id,
                **describe_sign(box.sign, catalogue),
                confidence=100.0,
                detection_confidence=100.0,
                box=box.box,
                candidates=[],
            )
            for box in release.boxes
        ]
        marks = {box.id: box.marks.model_dump() for box in release.boxes}
        release.reading = Reading(
            **read_signs(signs, grouped=manual_lines(signs, marks), marks=marks)
        )
    return release


def summary(row: dict) -> ReleaseSummary:
    return ReleaseSummary(
        id=row["id"],
        edition_id=row["set_id"],
        number=row["number"],
        title=row["title"],
        notes=row["notes"],
        owner=row["owner"],
        box_count=len(row["boxes"]),
        created_at=row["created_at"],
    )


def release(
    controller: BoxSetDataController,
    editions: EditionDataController,
    set_id: int,
    user: UserPublic,
    notes: str | None,
) -> Release:
    """Release the edition as it is now: a numbered snapshot others can vote on and cite. Needs the
    owner or manage level; only editions (merged copies) can be released."""
    record = access(controller, set_id, user, "manage")
    if record.get("kind") != "edition" or not record.get("tablet_slug"):
        raise Invalid("Only an edition of a tablet can be released: merge versions into one first.")
    copy = build(record)
    if not copy.boxes:
        raise Invalid("An edition with no boxes cannot be released.")
    snapshot = {
        "tablet": record["tablet_slug"],
        "title": copy.title,
        "notes": (notes or "").strip() or None,
        "version": copy.version,
        "width": copy.width,
        "height": copy.height,
        "boxes": [
            {
                "id": box.id,
                "box": box.box.model_dump(),
                "sign": box.sign,
                "source": box.source.model_dump() if box.source else None,
                "marks": box.marks.model_dump(),
            }
            for box in copy.boxes
        ],
        "merged_from": [item.model_dump() for item in copy.merged_from],
        "contributors": sorted(set(copy.contributors) | {copy.owner}),
    }
    release_id = editions.create_release(set_id, user.id, snapshot)
    return release_view(editions.release(release_id))


def releases_of(
    controller: BoxSetDataController, editions: EditionDataController, set_id: int, user: UserPublic
) -> list[ReleaseSummary]:
    """The releases of an edition the user can see, newest first."""
    access(controller, set_id, user)
    return [summary(row) for row in editions.releases_of(set_id)]


def visible_release(
    editions: EditionDataController,
    controller: BoxSetDataController,
    release_id: int,
    viewer: Callable[[], UserPublic | None],
) -> Release:
    """The release with its reading and citation; NotFound unless its edition is open to everyone
    or the user can open it. `viewer` finds the user, asked only for a private edition."""
    row = editions.release(release_id)
    if row is None:
        raise NotFound("Release not found.")
    if row["everyone"] == "none":
        user = viewer()
        share = controller.share_of(row["set_id"], user.id) if user else None
        if user is None or level_of(row["owner_id"], "none", user.id, share) is None:
            raise NotFound("Release not found.")
    release = release_view(row, reading=True)
    release.citation = edition_export.citation(release)
    return release


def voting(editions: EditionDataController, user: UserPublic | None) -> Voting:
    """Whether the user may vote, and why not."""
    if user is None:
        return Voting(allowed=False, reason="Log in to vote.")
    voter = editions.voter(user.id)
    if voter is None or not voter["can_vote"]:
        rights = editions.voting_rights(user.id) or {}
        why = f": {rights['reason']}" if rights.get("reason") else "."
        return Voting(allowed=False, reason=f"Your voting rights were removed by an admin{why}")
    if not voter["old_enough"]:
        return Voting(allowed=False, reason="New accounts can vote one day after they are made.")
    return Voting(allowed=True)


def tablet_editions(
    slug: str, editions: EditionDataController, user: UserPublic | None
) -> TabletEditions:
    """The released editions of a tablet open to everyone, with their votes, the accepted one, any
    admin override, the user's vote and whether they may vote."""
    rows = editions.tablet_releases(slug)
    counts = editions.vote_counts(slug)
    override = editions.current_override(slug)
    visible = {row["id"] for row in rows}
    if override and override["release_id"] not in visible:
        override = None  # its edition was made private since
    items = [
        EditionVotes(
            **summary(row).model_dump(),
            votes=counts.get(row["id"], (0, 0))[0],
            reviewer_votes=counts.get(row["id"], (0, 0))[1],
        )
        for row in rows
    ]
    accepted = override["release_id"] if override else None
    if accepted is None:
        backed = [item for item in items if item.votes]
        if backed:  # most votes; rows are oldest first, so max() keeps the earlier one on a tie
            accepted = max(backed, key=lambda item: item.votes).id
    for item in items:
        item.accepted = item.id == accepted
    items.sort(key=lambda item: (-item.accepted, -item.votes, item.created_at, item.id))
    return TabletEditions(
        slug=slug,
        items=items,
        accepted_release_id=accepted,
        override=Override(**override) if override else None,
        my_vote=editions.my_vote(slug, user.id) if user else None,
        voting=voting(editions, user),
    )


def accepted_copies(editions: EditionDataController) -> list[dict]:
    """Each tablet's accepted release, shaped like the training export's copies (one clean version
    per tablet instead of every copy): for GET /admin/export/corrections?accepted_only=true."""
    out = []
    for slug in editions.released_tablets():
        accepted = tablet_editions(slug, editions, None).accepted_release_id
        row = editions.release(accepted) if accepted else None
        if row is None:
            continue
        boxes = [
            {
                "id": box["id"],
                **box["box"],
                "sign": box["sign"],
                "origin": (box.get("source") or {}).get("kind") or "user",
                **{f"original_{name}": box["box"][name] for name in ("x", "y", "w", "h")},
                "model_sign": box["sign"],
            }
            for box in row["boxes"]
        ]
        out.append(
            {
                "id": row["id"],
                "image_stem": f"edition-{row['id']}",
                "owner_id": row["owner_id"],
                "owner_trusted": True,
                "analysis_id": None,
                "tablet_slug": slug,
                "start": "edition",
                "version": row["number"],
                "width": row["width"],
                "height": row["height"],
                "filename": None,
                "storage_key": None,
                "format": None,
                "boxes": boxes,
            }
        )
    return out


def vote(
    slug: str, editions: EditionDataController, user: UserPublic, release_id: int
) -> TabletEditions:
    """Back a release of this tablet (replacing the user's earlier choice for it); its owner is told."""
    allowed = voting(editions, user)
    if not allowed.allowed:
        raise Forbidden(allowed.reason)
    releases = {row["id"]: row for row in editions.tablet_releases(slug)}
    if release_id not in releases:
        raise NotFound("No such release of this tablet is open for voting.")
    editions.vote(slug, user.id, release_id)
    backed = releases[release_id]
    notify(
        [backed["owner_id"]],
        "vote",
        user.id,
        f"{user.username} backed your edition of {tablet_name(slug)} (release {backed['number']}).",
        f"/editions/{backed['id']}",
        slug,
    )
    return tablet_editions(slug, editions, user)


def withdraw_vote(slug: str, editions: EditionDataController, user: UserPublic) -> TabletEditions:
    editions.unvote(slug, user.id)
    return tablet_editions(slug, editions, user)


def override(
    slug: str, editions: EditionDataController, admin: UserPublic, release_id: int, comment: str
) -> TabletEditions:
    """Choose the tablet's accepted edition over the vote (admins), with a reason everyone sees;
    the votes stay visible. The owners of its releases are told."""
    releases = {row["id"]: row for row in editions.tablet_releases(slug)}
    if release_id not in releases:
        raise NotFound("No such release of this tablet is open to everyone.")
    editions.set_override(slug, release_id, admin.id, comment)
    chosen = releases[release_id]
    notify(
        {row["owner_id"] for row in releases.values()},
        "override",
        admin.id,
        f"An admin ({admin.username}) chose {chosen['owner']}'s edition (release {chosen['number']}) as the "
        f"accepted edition of {tablet_name(slug)}: {quote(comment, 160)}",
        f"/tablets/{slug}",
        slug,
    )
    return tablet_editions(slug, editions, admin)


def clear_override(
    slug: str, editions: EditionDataController, admin: UserPublic, comment: str
) -> TabletEditions:
    """Return the choice to the vote (admins), with a reason kept on record."""
    if not editions.clear_override(slug, admin.id, comment):
        raise NotFound("This tablet has no override.")
    notify(
        {row["owner_id"] for row in editions.tablet_releases(slug)},
        "override",
        admin.id,
        f"An admin ({admin.username}) returned the accepted edition of {tablet_name(slug)} to the vote: "
        f"{quote(comment, 160)}",
        f"/tablets/{slug}",
        slug,
    )
    return tablet_editions(slug, editions, admin)


def voting_rights(editions: EditionDataController, user_id: int) -> VotingRights:
    rights = editions.voting_rights(user_id)
    if rights is None:
        raise NotFound("User not found.")
    return VotingRights(**rights)


def set_voting_rights(
    editions: EditionDataController, admin: UserPublic, user_id: int, can_vote: bool, reason: str
) -> VotingRights:
    """Remove or restore an account's voting rights (admins), with a reason the account is shown.
    Its votes are kept but not counted while removed. Admins cannot change their own."""
    if user_id == admin.id:
        raise Invalid("You cannot change your own voting rights.")
    if not editions.set_voting_rights(user_id, admin.id, can_vote, reason):
        raise NotFound("User not found.")
    notify(
        [user_id],
        "voting_rights",
        admin.id,
        f"An admin ({admin.username}) {'restored' if can_vote else 'removed'} your voting rights "
        f"on editions: {quote(reason, 160)}",
        None,
    )
    return VotingRights(**editions.voting_rights(user_id))

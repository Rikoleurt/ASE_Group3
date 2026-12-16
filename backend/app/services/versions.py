"""A corpus tablet's versions, comparing them and merging them (scholars' workbench, stories C, D).

A tablet's versions are the scholars' published boxes, the model's, and every corrected copy the
user can open (theirs, and others' shared with them or with everyone; see sharing.py). Comparing
matches their boxes by overlap into places (box_matching.py); merging keeps one box per place in
a new edition of the user's own.
"""

import re
from itertools import combinations

from backend.app import box_matching, corpus, glyph_index
from backend.app.box_edits import marks_of
from backend.app.data_controller.analysis_data_controller import describe_sign
from backend.app.data_controller.box_set_data_controller import BoxSetDataController
from backend.app.model.user import UserPublic
from backend.app.model.versions import (
    Agreement,
    CompareCluster,
    MergeRequest,
    TabletComparison,
    TabletVersion,
    TabletVersions,
    VersionBox,
)
from backend.app.notifications import notify, tablet_name
from backend.app.services.box_sets import access, active_catalogue
from backend.app.services.errors import Conflict, Invalid, NotFound, Unavailable
from backend.app.sharing import level_of

MAX_COMPARE = 6
VERSION_KEY = r"^(scholar|model|copy:[1-9][0-9]{0,19})$"
CHANGED = "The versions changed since you opened the merge. Reload to see the changes."

Version = tuple[TabletVersion, list[dict], int | None]  # description, boxes, a copy's owner id


def find_tablet(slug: str) -> tuple[glyph_index.GlyphIndex, str]:
    """The corpus index and the tablet's name; Unavailable without the corpus, NotFound for an
    unknown tablet."""
    try:
        index = glyph_index.get_index()
    except glyph_index.CorpusMissing as error:
        raise Unavailable(str(error)) from error
    if slug not in index.slugs:
        raise NotFound("Tablet not found.")
    return index, index.slugs[slug]


def _drawing(slug: str):
    path = glyph_index.tracing_path(slug)
    if path is None:
        raise NotFound(f"This tablet's drawing is not on this server. {corpus.DOWNLOAD_HINT}")
    return path


def _copy_version(row: dict, user_id: int) -> TabletVersion:
    level = level_of(row["owner_id"], row.get("everyone") or "none", user_id, row.get("share"))
    return TabletVersion(
        key=f"copy:{row['id']}",
        kind="edition" if row.get("kind") == "edition" else "copy",
        title=row.get("title"),
        owner=row["owner"],
        mine=row["owner_id"] == user_id,
        permission=level,
        box_count=row.get("box_count"),
        version=row.get("version"),
        updated_at=row.get("updated_at"),
    )


def list_versions(
    controller: BoxSetDataController, slug: str, user: UserPublic | None
) -> TabletVersions:
    """The scholars' boxes, the model's (with a login), and the corrected copies the user can
    open, their own first. Logged out, only the first two."""
    index, tablet = find_tablet(slug)
    items = [
        TabletVersion(
            key="scholar", kind="scholar", box_count=len(corpus.scholar_signs(index, slug))
        ),
        TabletVersion(key="model", kind="model", needs_login=True),
    ]
    if user is not None:
        rows = controller.versions_for_tablet(user.id, slug)
        items.extend(_copy_version(row, user.id) for row in rows)
    return TabletVersions(slug=slug, tablet=tablet, items=items)


def _boxes(signs, origin: str) -> list[dict]:
    return [
        {"id": sign.id, "box": sign.box.model_dump(), "sign": sign.sign, "origin": origin}
        for sign in signs
    ]


def resolve(
    key: str, slug: str, index, user: UserPublic, controller: BoxSetDataController
) -> Version:
    """A version's description, its boxes (each with its origin) and, for a copy, its owner's id;
    NotFound for a copy the user cannot see or of another tablet."""
    if key == "scholar":
        boxes = _boxes(corpus.scholar_signs(index, slug), "scholar")
        return TabletVersion(key=key, kind="scholar", box_count=len(boxes)), boxes, None
    if key == "model":
        path = _drawing(slug)
        try:
            boxes = _boxes(corpus.model_signs(slug, path), "model")
        except (corpus.ReaderMissing, corpus.ReaderBusy) as error:
            raise Unavailable(str(error)) from error
        except (FileNotFoundError, RuntimeError) as error:
            raise Unavailable("The sign reader is unavailable.") from error
        return TabletVersion(key=key, kind="model", box_count=len(boxes)), boxes, None
    record = access(controller, int(key.split(":")[1]), user)
    if record.get("tablet_slug") != slug:
        raise NotFound("Corrected copy not found.")
    boxes = [
        {
            "id": row["id"],
            "box": {name: row[name] for name in ("x", "y", "w", "h")},
            "sign": row["sign"],
            "origin": row["origin"],
            "marks": marks_of(row.get("marks")),
        }
        for row in record["boxes"]
        if not row["deleted"]
    ]
    version = TabletVersion(
        key=key,
        kind="edition" if record.get("kind") == "edition" else "copy",
        title=record.get("title"),
        owner=record["owner"],
        mine=record["owner_id"] == user.id,
        permission=record["permission"],
        box_count=len(boxes),
        version=record["version"],
        updated_at=record["updated_at"],
    )
    return version, boxes, record["owner_id"]


def compare(
    controller: BoxSetDataController, slug: str, keys: list[str], user: UserPublic
) -> TabletComparison:
    """Two to six versions side by side: their boxes matched into places, each place agreeing,
    differing in sign or missing from some versions, in reading order; and how often each pair
    of versions agrees."""
    keys = list(dict.fromkeys(keys))
    if len(keys) < 2 or not all(re.fullmatch(VERSION_KEY, key) for key in keys):
        raise Invalid("Give 2 to 6 different versions: scholar, model or copy:<id>.")
    index, tablet = find_tablet(slug)
    path = _drawing(slug)
    found = [resolve(key, slug, index, user, controller) for key in keys]
    clusters = box_matching.cluster({version.key: boxes for version, boxes, _owner in found})
    catalogue = active_catalogue()

    def labelled(box: dict) -> VersionBox:
        label = describe_sign(box["sign"], catalogue)["label"] if box["sign"] else None
        return VersionBox(id=box["id"], box=box["box"], sign=box["sign"], label=label)

    width, height = corpus.image_size(path)
    return TabletComparison(
        slug=slug,
        tablet=tablet,
        width=width,
        height=height,
        image_url=f"/tablets/{slug}/image",
        versions=[version for version, _boxes, _owner in found],
        clusters=[
            CompareCluster(
                box=place.box,
                members={key: labelled(box) for key, box in place.members.items()},
                status=place.status(keys),
                moved=place.moved,
            )
            for place in clusters
        ],
        agreement=[
            Agreement(a=a, b=b, same=same, total=total)
            for a, b in combinations(keys, 2)
            for same, total in [box_matching.agreement(clusters, a, b)]
        ],
    )


def _check_unchanged(request: MergeRequest, found: list[Version]) -> None:
    """Conflict if a copy changed since the merge page loaded it."""
    for source, (version, _boxes, _owner) in zip(request.sources, found):
        if source.version is not None and version.version != source.version:
            name = f"{version.owner}'s {version.kind}" if version.owner else source.key
            raise Conflict(f"{name} changed since you opened the merge. Reload to see the changes.")


def _kept_boxes(places, picks: list[str | None], described: dict) -> list[dict]:
    """The box each place keeps (none where its pick is None), with where it came from."""
    boxes = []
    for place, pick in zip(places, picks):
        if pick is None:
            continue
        if pick not in place.members:
            raise Invalid("Each place can only keep a box one of its versions has there.")
        chosen = place.members[pick]
        version, owner_id = described[pick]
        copied = pick.startswith("copy:")
        boxes.append(
            {
                "box": chosen["box"],
                "sign": chosen["sign"],
                "origin": chosen["origin"],
                "source_kind": "copy" if copied else pick,
                "source_set_id": int(pick[5:]) if copied else None,
                "source_box_id": chosen["id"],
                "source_version": version.version if copied else None,
                "source_author_id": owner_id if copied else None,
                "marks": chosen.get("marks"),
            }
        )
    if not boxes:
        raise Invalid("Keep at least one box.")
    return boxes


def merge(controller: BoxSetDataController, request: MergeRequest, user: UserPublic) -> int:
    """A new edition of the user's own from the picked boxes; its id.

    The places are worked out again from the versions as they are now, exactly as `compare`
    does for the same sources in the same order; a copy that changed since (its `version`
    differs), or a different number of places, is a Conflict. Each box keeps where it came from
    and its author, who is credited on the edition and told about it."""
    keys = [source.key for source in request.sources]
    if len(set(keys)) != len(keys):
        raise Invalid("Give each version once.")
    index, _name = find_tablet(request.tablet)
    path = _drawing(request.tablet)
    found = [resolve(key, request.tablet, index, user, controller) for key in keys]
    _check_unchanged(request, found)
    places = box_matching.cluster({version.key: boxes for version, boxes, _owner in found})
    if len(request.picks) != len(places):
        raise Conflict(CHANGED)
    described = {version.key: (version, owner) for version, _boxes, owner in found}
    boxes = _kept_boxes(places, request.picks, described)
    merged_from = [
        {
            "key": version.key,
            "kind": version.kind,
            "title": version.title,
            "owner": version.owner,
            "version": version.version,
        }
        for version, _boxes, _owner in found
    ]
    width, height = corpus.image_size(path)
    set_id = controller.create_edition(
        user.id, request.tablet, request.title, width, height, boxes, merged_from
    )
    # The owners of the copies whose boxes were kept (the scholars and the model are no one to tell).
    used = {
        described[f"copy:{kept['source_set_id']}"][1]
        for kept in boxes
        if kept["source_kind"] == "copy"
    }
    notify(
        used,
        "merge",
        user.id,
        f"{user.username} merged boxes from your copy of {tablet_name(request.tablet)} into an edition.",
        f"/box-sets/{set_id}",
        request.tablet,
    )
    return set_id

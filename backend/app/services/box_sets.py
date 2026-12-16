"""Corrected copies as the API shows them, and who may open them (#83, #84).

`access` decides, through sharing.py, whether a user may see a copy and do something with it:
NotFound if they may not see it (as if it did not exist), Forbidden if they may see it but not
do that. `build` turns a stored copy into the BoxSet the API returns, with its reading.
"""

import json

from backend.app import tablet_demo
from backend.app.box_edits import GEOMETRY, marks_of, same, state
from backend.app.data_controller.analysis_data_controller import describe_sign, read_signs
from backend.app.data_controller.box_set_data_controller import BoxSetDataController
from backend.app.model.analysis import DetectedSign
from backend.app.model.box_set import (
    BoxMarks,
    BoxSet,
    BoxSetSource,
    BoxSource,
    EditedBox,
    MergedFrom,
    Reading,
)
from backend.app.model.user import UserPublic
from backend.app.reading_pipeline.lines import group_lines
from backend.app.services.errors import Forbidden, NotFound
from backend.app.sharing import REFUSALS, allows, level_of


def active_catalogue() -> dict:
    """The active classifier's sign catalogue, or {} without one."""
    classifier = tablet_demo.active_classifier()
    return tablet_demo.sign_catalogue(classifier) if classifier else {}


def _edited(row: dict) -> EditedBox:
    box = {name: row[name] for name in GEOMETRY}
    original = (
        None
        if row["original_x"] is None
        else state({name: row[f"original_{name}"] for name in GEOMETRY}, row["model_sign"])
    )
    candidates = row["candidates"]
    return EditedBox(
        id=row["id"],
        box=box,
        sign=row["sign"],
        origin=row["origin"],
        model_sign=row["model_sign"],
        model_confidence=row["model_confidence"],
        candidates=json.loads(candidates)
        if isinstance(candidates, (str, bytes))
        else candidates or [],
        changed=original is None
        or not same(original, state(box, row["sign"], marks=row.get("marks"))),
        marks=BoxMarks(**marks_of(row.get("marks"))),
        source=BoxSource(
            kind=row["source_kind"],
            box_id=row.get("source_box_id"),
            copy_id=row.get("source_set_id"),
            version=row.get("source_version"),
            author=row.get("source_author"),
        )
        if row.get("source_kind")
        else None,
    )


def manual_lines(
    signs: list[DetectedSign], marks: dict[int, dict]
) -> list[list[DetectedSign]] | None:
    """The lines in the order a scholar set by hand (each box's line, then seq, then left to
    right), followed by the boxes they did not place, grouped as usual; None when none is set."""
    placed = [sign for sign in signs if marks.get(sign.id, {}).get("line") is not None]
    if not placed:
        return None
    lines: dict[int, list[DetectedSign]] = {}
    for sign in placed:
        lines.setdefault(marks[sign.id]["line"], []).append(sign)
    ordered = [
        sorted(line, key=lambda s: (marks[s.id]["seq"] is None, marks[s.id]["seq"] or 0, s.box.x))
        for _number, line in sorted(lines.items())
    ]
    rest = [sign for sign in signs if sign not in placed]
    return ordered + (group_lines(rest) if rest else [])


def _reading(boxes: list[EditedBox]) -> Reading:
    catalogue = active_catalogue()
    signs = []
    for box in boxes:
        # The model's confidence still describes a box the user left as the model read it;
        # a box the user drew or named is the user's call.
        kept = not box.changed and box.model_confidence is not None
        confidence = box.model_confidence if kept else 100.0
        signs.append(
            DetectedSign(
                id=box.id,
                **describe_sign(box.sign, catalogue),
                confidence=confidence,
                detection_confidence=confidence,
                box=box.box,
                candidates=box.candidates,
            )
        )
    marks = {box.id: box.marks.model_dump() for box in boxes}
    return Reading(**read_signs(signs, grouped=manual_lines(signs, marks), marks=marks))


def _merged_from(value) -> list[MergedFrom]:
    items = json.loads(value) if isinstance(value, (str, bytes)) else value or []
    return [MergedFrom(**item) for item in items]


def build(record: dict) -> BoxSet:
    boxes = [_edited(row) for row in record["boxes"] if not row["deleted"]]
    source = (
        BoxSetSource(
            kind="analysis", analysis_id=record["analysis_id"], filename=record["filename"]
        )
        if record["analysis_id"] is not None
        else BoxSetSource(kind="tablet", tablet=record["tablet_slug"])
    )
    return BoxSet(
        id=record["id"],
        owner=record["owner"],
        permission=record.get("permission", "owner"),
        everyone=record.get("everyone") or "none",
        source=source,
        title=record.get("title"),
        kind=record.get("kind") or "copy",
        merged_from=_merged_from(record.get("merged_from")),
        contributors=record.get("contributors") or [],
        start=record["start"],
        version=record["version"],
        width=record["width"],
        height=record["height"],
        image_url=f"/box-sets/{record['id']}/image",
        created_at=record["created_at"],
        updated_at=record["updated_at"],
        boxes=boxes,
        reading=_reading(boxes),
    )


def access(
    controller: BoxSetDataController, set_id: int, user: UserPublic, needed: str = "view"
) -> dict:
    """The copy, with the user's level on it as record["permission"]; 404 if they may not see it,
    403 if they may see it but not do what needs `needed`."""
    record = controller.load(set_id)
    share = (
        controller.share_of(set_id, user.id) if record and record["owner_id"] != user.id else None
    )
    level = (
        level_of(record["owner_id"], record.get("everyone") or "none", user.id, share)
        if record
        else None
    )
    if level is None:
        raise NotFound("Corrected copy not found.")
    if not allows(level, needed):
        raise Forbidden(REFUSALS[needed])
    record["permission"] = level
    return record


def current_copy(controller: BoxSetDataController, set_id: int, level: str = "owner") -> BoxSet:
    record = controller.load(set_id)
    if record is None:  # deleted while this request ran
        raise NotFound("Corrected copy not found.")
    return build({**record, "permission": level})

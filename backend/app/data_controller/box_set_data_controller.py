"""SQL for corrected copies (#83). The editing rules are in backend/app/box_edits.py."""

import json
from datetime import datetime, timezone

from mysql.connector.errorcode import ER_DUP_ENTRY
from mysql.connector.errors import IntegrityError

from backend.app.box_edits import GEOMETRY, marks_of
from backend.app.data_controller.data_controller import DataController

BOX_COLUMNS = (
    "id, x, y, w, h, sign, deleted, origin, original_x, original_y, original_w, original_h, "
    "model_sign, model_confidence, candidates, source_kind, source_set_id, source_box_id, "
    "source_version, source_author_id, marks"
)
MAX_VERSIONS = 100  # copies listed per tablet


class StaleVersion(Exception):
    """The copy was saved by someone else since the editor loaded it."""


class NotEditable(Exception):
    """The analysis cannot be corrected (generic model, or no kept image)."""


class MissingChange(Exception):
    """No such change on this copy."""


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class BoxSetDataController(DataController):
    def find_for_analysis(self, owner_id: int, analysis_id: int) -> int | None:
        rows = self._rows(
            "SELECT id FROM box_set WHERE owner_id = %s AND analysis_id = %s",
            (owner_id, analysis_id),
        )
        return rows[0]["id"] if rows else None

    def find_for_tablet(self, owner_id: int, slug: str) -> int | None:
        """The owner's most recently changed copy of a corpus tablet (they may have several)."""
        rows = self._rows(
            "SELECT id FROM box_set WHERE owner_id = %s AND tablet_slug = %s "
            "ORDER BY updated_at DESC, id DESC LIMIT 1",
            (owner_id, slug),
        )
        return rows[0]["id"] if rows else None

    def create_from_tablet(
        self,
        owner_id: int,
        slug: str,
        start: str,
        signs: list[dict],
        width: int,
        height: int,
        *,
        new: bool = False,
        title: str | None = None,
    ) -> tuple[int, bool]:
        """The owner's latest copy of a corpus tablet, or a new one (always when `new`) made from the
        given boxes (model's or scholars'). Each sign is {"id", "box": {...}, "sign", "confidence",
        "candidates"}; its id is kept as the box's source."""
        if not new and (existing := self.find_for_tablet(owner_id, slug)) is not None:
            return existing, False
        return self._insert(owner_id, None, slug, start, width, height, signs, title=title), True

    def versions_for_tablet(self, user_id: int, slug: str) -> list[dict]:
        """The copies of a tablet the user can open: their own, and others' shared with them or with
        everyone. Their own first, then the most recently changed."""
        return self._rows(
            "SELECT s.id, s.owner_id, u.username AS owner, s.title, s.kind, s.start, s.everyone, s.version, "
            "sh.permission AS share, s.created_at, s.updated_at, "
            "(SELECT COUNT(*) FROM box b WHERE b.set_id = s.id AND NOT b.deleted) AS box_count "
            "FROM box_set s JOIN `user` u ON u.id = s.owner_id "
            "LEFT JOIN box_set_share sh ON sh.set_id = s.id AND sh.user_id = %s "
            "WHERE s.tablet_slug = %s AND (s.owner_id = %s OR sh.user_id IS NOT NULL OR s.everyone <> 'none') "
            "ORDER BY s.owner_id = %s DESC, s.updated_at DESC, s.id DESC LIMIT %s",
            (user_id, slug, user_id, user_id, MAX_VERSIONS),
        )

    def create_from_analysis(self, owner_id: int, analysis_id: int) -> tuple[int, bool] | None:
        """The owner's copy of their own analysis, made from the model's boxes if it does not exist yet.
        Returns (id, created), or None when the analysis is not theirs. Raises NotEditable."""
        existing = self.find_for_analysis(owner_id, analysis_id)
        if existing is not None:
            return existing, False
        rows = self._rows(
            "SELECT a.result_json, i.storage_key AS image_key FROM analysis a "
            "LEFT JOIN analysis_image i ON i.analysis_id = a.id WHERE a.user_id = %s AND a.id = %s",
            (owner_id, analysis_id),
        )
        if not rows:
            return None
        result = json.loads(rows[0]["result_json"])
        if not result.get("trained"):
            raise NotEditable(
                "Boxes from the generic model are objects, not Linear A signs, so they cannot be corrected."
            )
        if rows[0]["image_key"] is None:
            raise NotEditable(
                "This analysis was saved before images were kept, so its boxes cannot be shown to edit."
            )
        try:
            set_id = self._insert(
                owner_id,
                analysis_id,
                None,
                "model",
                result["width"],
                result["height"],
                result.get("signs", []),
            )
        except IntegrityError as error:
            # Two tabs pressed "Correct the boxes" at once: the other one made the copy.
            if error.errno != ER_DUP_ENTRY:
                raise
            return self.find_for_analysis(owner_id, analysis_id), False
        return set_id, True

    def _insert(
        self,
        owner_id: int,
        analysis_id: int | None,
        slug: str | None,
        start: str,
        width: int,
        height: int,
        signs: list[dict],
        *,
        title: str | None = None,
    ) -> int:
        """A new copy and its starting boxes, in one transaction. `start` is also each box's origin,
        and each box records the sign it started as (its id among the model's or scholars' signs)."""
        stamp = _now()
        with self.connection() as connection:
            cursor = connection.cursor()
            try:
                cursor.execute(
                    "INSERT INTO box_set (owner_id, analysis_id, tablet_slug, title, start, version, width, height, "
                    "created_at, updated_at) VALUES (%s, %s, %s, %s, %s, 0, %s, %s, %s, %s)",
                    (owner_id, analysis_id, slug, title, start, width, height, stamp, stamp),
                )
                set_id = cursor.lastrowid
                # A scholar's box carries no model confidence.
                boxes = [
                    (
                        set_id,
                        *(sign["box"][name] for name in GEOMETRY),
                        sign.get("sign"),
                        start,
                        *(sign["box"][name] for name in GEOMETRY),
                        sign.get("sign"),
                        sign.get("confidence") if start == "model" else None,
                        json.dumps(sign.get("candidates") or []),
                        start,
                        sign.get("id"),
                    )
                    for sign in signs
                ]
                if boxes:
                    cursor.executemany(
                        "INSERT INTO box (set_id, x, y, w, h, sign, origin, original_x, original_y, original_w, "
                        "original_h, model_sign, model_confidence, candidates, source_kind, source_box_id) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                        boxes,
                    )
            finally:
                cursor.close()
        return set_id

    def create_edition(
        self,
        owner_id: int,
        slug: str,
        title: str | None,
        width: int,
        height: int,
        boxes: list[dict],
        merged_from: list[dict],
    ) -> int:
        """A new edition of a tablet merged from several versions (workbench, story D), in one
        transaction. Each box is {"box", "sign", "origin", "source_kind", "source_set_id",
        "source_box_id", "source_version", "source_author_id"}; it starts unchanged."""
        stamp = _now()
        with self.connection() as connection:
            cursor = connection.cursor()
            try:
                cursor.execute(
                    "INSERT INTO box_set (owner_id, analysis_id, tablet_slug, title, kind, merged_from, start, version, "
                    "width, height, created_at, updated_at) VALUES (%s, NULL, %s, %s, 'edition', %s, 'scholar', 0, "
                    "%s, %s, %s, %s)",
                    (owner_id, slug, title, json.dumps(merged_from), width, height, stamp, stamp),
                )
                set_id = cursor.lastrowid
                rows = [
                    (
                        set_id,
                        *(item["box"][name] for name in GEOMETRY),
                        item.get("sign"),
                        item["origin"],
                        *(item["box"][name] for name in GEOMETRY),
                        item.get("sign"),
                        json.dumps([]),
                        item["source_kind"],
                        item.get("source_set_id"),
                        item.get("source_box_id"),
                        item.get("source_version"),
                        item.get("source_author_id"),
                        json.dumps(marks_of(item.get("marks"))),
                    )
                    for item in boxes
                ]
                if rows:
                    cursor.executemany(
                        "INSERT INTO box (set_id, x, y, w, h, sign, origin, original_x, original_y, original_w, "
                        "original_h, model_sign, candidates, source_kind, source_set_id, source_box_id, "
                        "source_version, source_author_id, marks) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                        rows,
                    )
            finally:
                cursor.close()
        return set_id

    def contributors(self, set_id: int) -> list[str]:
        """Usernames credited for a copy: the authors of the boxes merged into it, and everyone
        who saved a change to it, in alphabetical order."""
        rows = self._rows(
            "SELECT DISTINCT u.username FROM `user` u WHERE u.id IN ("
            "SELECT b.source_author_id FROM box b WHERE b.set_id = %s AND b.source_author_id IS NOT NULL "
            "UNION SELECT c.author_id FROM box_change c WHERE c.set_id = %s) ORDER BY u.username",
            (set_id, set_id),
        )
        return [row["username"] for row in rows]

    def load(self, set_id: int) -> dict | None:
        """The copy with its owner, source and every box (deleted ones too, for undo); None if missing."""
        sets = self._rows(
            "SELECT s.id, s.owner_id, u.username AS owner, s.analysis_id, s.tablet_slug, s.title, s.kind, "
            "s.merged_from, s.start, "
            "s.version, s.everyone, "
            "s.width, s.height, s.created_at, s.updated_at, a.filename FROM box_set s "
            "JOIN `user` u ON u.id = s.owner_id LEFT JOIN analysis a ON a.id = s.analysis_id WHERE s.id = %s",
            (set_id,),
        )
        if not sets:
            return None
        found = sets[0]
        found["boxes"] = self._rows(
            "SELECT "
            + ", ".join(f"b.{column.strip()}" for column in BOX_COLUMNS.split(","))
            + ", su.username AS source_author FROM box b LEFT JOIN `user` su ON su.id = b.source_author_id "
            "WHERE b.set_id = %s ORDER BY b.id",
            (set_id,),
        )
        found["contributors"] = self.contributors(set_id)
        return found

    # Sharing (#84). The rules are in backend/app/sharing.py.

    def share_of(self, set_id: int, user_id: int) -> str | None:
        """The level this copy is shared with the user at, or None."""
        rows = self._rows(
            "SELECT permission FROM box_set_share WHERE set_id = %s AND user_id = %s",
            (set_id, user_id),
        )
        return rows[0]["permission"] if rows else None

    def delete(self, set_id: int) -> None:
        self._rows("DELETE FROM box_set WHERE id = %s", (set_id,), fetch=False)

    def image(self, set_id: int) -> tuple[str, str] | None:
        """Storage key and format of the copy's image (an upload's kept image)."""
        rows = self._rows(
            "SELECT i.storage_key, a.format FROM box_set s JOIN analysis a ON a.id = s.analysis_id "
            "JOIN analysis_image i ON i.analysis_id = a.id WHERE s.id = %s",
            (set_id,),
        )
        return (rows[0]["storage_key"], rows[0]["format"]) if rows else None

"""SQL for editing a corrected copy and its history (#83): apply a batch of changes, undo one,
list them. Each edit locks the copy's row and checks its version, so two editors cannot both
save over the same version; the rules for what a change does are in backend/app/box_edits.py."""

import json
from datetime import datetime, timezone
from typing import Callable

from backend.app.box_edits import GEOMETRY, Step, marks_of, plan, plan_revert, state
from backend.app.data_controller.box_set_data_controller import (
    MissingChange,
    StaleVersion,
)
from backend.app.data_controller.data_controller import DataController
from backend.app.model.box_set import Change


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _box_state(row: dict) -> dict:
    return state(row, row["sign"], row["deleted"], row.get("marks"))


class BoxEditDataController(DataController):
    def apply(
        self,
        set_id: int,
        author_id: int,
        version: int,
        changes: list[Change],
        known_sign: Callable[[str], str | None],
    ) -> int:
        """Apply one save; returns the new version (unchanged if nothing changed).
        Raises StaleVersion, or EditError (box_edits) before anything is written."""
        with self.connection() as connection:
            cursor = connection.cursor(dictionary=True)
            try:
                current = self._lock(cursor, set_id, version)
                cursor.execute(
                    "SELECT id, x, y, w, h, sign, deleted, marks FROM box WHERE set_id = %s",
                    (set_id,),
                )
                boxes = {row["id"]: _box_state(row) for row in cursor.fetchall()}
                steps = plan(changes, boxes, known_sign)
                if not steps:
                    return current
                for step in steps:
                    if step.action == "add":
                        box = step.after["box"]
                        cursor.execute(
                            "INSERT INTO box (set_id, x, y, w, h, sign, origin, marks) "
                            "VALUES (%s, %s, %s, %s, %s, %s, 'user', %s)",
                            (
                                set_id,
                                *(box[name] for name in GEOMETRY),
                                step.after["sign"],
                                json.dumps(marks_of(step.after.get("marks"))),
                            ),
                        )
                        step.box_id = cursor.lastrowid
                    else:
                        self._write_box(cursor, step)
                    self._record(cursor, set_id, author_id, current + 1, step)
                return self._bump(cursor, set_id, current)
            finally:
                cursor.close()

    def revert(
        self,
        set_id: int,
        author_id: int,
        change_id: int,
        version: int,
        known_sign: Callable[[str], str | None] | None = None,
    ) -> int:
        """Undo one change; returns the new version. Raises StaleVersion, MissingChange or EditError."""
        with self.connection() as connection:
            cursor = connection.cursor(dictionary=True)
            try:
                current = self._lock(cursor, set_id, version)
                cursor.execute(
                    "SELECT id, action, box_id, before_state, after_state, reverts_id, reverted_by_id "
                    "FROM box_change WHERE id = %s AND set_id = %s",
                    (change_id, set_id),
                )
                row = cursor.fetchone()
                if row is None:
                    raise MissingChange()
                cursor.execute(
                    "SELECT id, x, y, w, h, sign, deleted, marks FROM box WHERE id = %s",
                    (row["box_id"],),
                )
                box = cursor.fetchone()
                change = {
                    "id": row["id"],
                    "box_id": row["box_id"],
                    "reverted_by": row["reverted_by_id"],
                    "before": json.loads(row["before_state"]) if row["before_state"] else None,
                    "after": json.loads(row["after_state"]),
                }
                cursor.execute(
                    "SELECT COUNT(*) AS live FROM box WHERE set_id = %s AND deleted = FALSE",
                    (set_id,),
                )
                live = cursor.fetchone()["live"]
                step = plan_revert(change, _box_state(box) if box else None, live, known_sign)
                self._write_box(cursor, step)
                revert_id = self._record(cursor, set_id, author_id, current + 1, step)
                cursor.execute(
                    "UPDATE box_change SET reverted_by_id = %s WHERE id = %s",
                    (revert_id, change_id),
                )
                if row["action"] == "revert" and row["reverts_id"] is not None:
                    # Undoing an undo: the change it undid is in effect again, so it can be undone again.
                    cursor.execute(
                        "UPDATE box_change SET reverted_by_id = NULL WHERE id = %s",
                        (row["reverts_id"],),
                    )
                return self._bump(cursor, set_id, current)
            finally:
                cursor.close()

    def changes(self, set_id: int, limit: int, before: int | None = None) -> list[dict]:
        """Newest first, one extra row to tell whether there are older ones."""
        clause, params = (
            (" AND c.id < %s", (set_id, before, limit + 1)) if before else ("", (set_id, limit + 1))
        )
        rows = self._rows(
            "SELECT c.id, c.author_id, u.username, c.created_at, c.version, c.action, c.box_id, c.before_state, "
            "c.after_state, c.reverts_id, c.reverted_by_id FROM box_change c LEFT JOIN `user` u ON u.id = c.author_id "
            "WHERE c.set_id = %s" + clause + " ORDER BY c.id DESC LIMIT %s",
            params,
        )
        for row in rows:
            row["before_state"] = json.loads(row["before_state"]) if row["before_state"] else None
            row["after_state"] = json.loads(row["after_state"])
        return rows

    @staticmethod
    def _lock(cursor, set_id: int, version: int) -> int:
        # Locks the copy until the transaction ends, so two saves cannot interleave.
        cursor.execute("SELECT version FROM box_set WHERE id = %s FOR UPDATE", (set_id,))
        row = cursor.fetchone()
        if row is None or row["version"] != version:
            raise StaleVersion()
        return row["version"]

    @staticmethod
    def _write_box(cursor, step: Step) -> None:
        box = step.after["box"]
        cursor.execute(
            "UPDATE box SET x = %s, y = %s, w = %s, h = %s, sign = %s, deleted = %s, marks = %s WHERE id = %s",
            (
                *(box[name] for name in GEOMETRY),
                step.after["sign"],
                step.after["deleted"],
                json.dumps(marks_of(step.after.get("marks"))),
                step.box_id,
            ),
        )

    @staticmethod
    def _record(cursor, set_id: int, author_id: int, version: int, step: Step) -> int:
        cursor.execute(
            "INSERT INTO box_change (set_id, author_id, created_at, version, action, box_id, before_state, "
            "after_state, reverts_id) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                set_id,
                author_id,
                _now(),
                version,
                step.action,
                step.box_id,
                json.dumps(step.before) if step.before is not None else None,
                json.dumps(step.after),
                step.reverts,
            ),
        )
        return cursor.lastrowid

    @staticmethod
    def _bump(cursor, set_id: int, current: int) -> int:
        cursor.execute(
            "UPDATE box_set SET version = %s, updated_at = %s WHERE id = %s",
            (current + 1, _now(), set_id),
        )
        return current + 1

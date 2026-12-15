"""SQL for comments on a corrected copy and its boxes (#86)."""

from datetime import datetime, timezone

from backend.app.data_controller.data_controller import DataController


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class BoxCommentDataController(DataController):
    def comments(self, set_id: int, box_id: int | None = None, limit: int = 500) -> list[dict]:
        """The newest `limit` comments, oldest first; with box_id, that box's thread only."""
        clause, params = (
            (" AND c.box_id = %s", (set_id, box_id)) if box_id is not None else ("", (set_id,))
        )
        rows = self._rows(
            "SELECT c.id, c.box_id, c.author_id, u.username, c.body, c.created_at FROM box_comment c "
            "LEFT JOIN `user` u ON u.id = c.author_id WHERE c.set_id = %s"
            + clause
            + " ORDER BY c.id DESC LIMIT %s",
            (*params, limit),
        )
        return rows[::-1]

    def comment(self, set_id: int, comment_id: int) -> dict | None:
        rows = self._rows(
            "SELECT id, author_id FROM box_comment WHERE id = %s AND set_id = %s",
            (comment_id, set_id),
        )
        return rows[0] if rows else None

    def add_comment(self, set_id: int, box_id: int | None, author_id: int, body: str) -> dict:
        stamp = _now()
        with self.connection() as connection:
            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute(
                    "INSERT INTO box_comment (set_id, box_id, author_id, body, created_at) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (set_id, box_id, author_id, body, stamp),
                )
                comment_id = cursor.lastrowid
                cursor.execute("SELECT username FROM `user` WHERE id = %s", (author_id,))
                author = cursor.fetchone()
            finally:
                cursor.close()
        return {
            "id": comment_id,
            "box_id": box_id,
            "author_id": author_id,
            "username": author["username"] if author else None,
            "body": body,
            "created_at": stamp,
        }

    def delete_comment(self, comment_id: int) -> None:
        self._rows("DELETE FROM box_comment WHERE id = %s", (comment_id,), fetch=False)

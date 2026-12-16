"""The notification table: add, page, count unread, mark read (scholars' workbench, story I)."""

from datetime import datetime, timezone

from backend.app.data_controller.data_controller import DataController


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class NotificationDataController(DataController):
    def add(self, rows: list[tuple]) -> None:
        """rows: (user_id, kind, actor_id, message, link, tablet_slug, created_at)."""
        with self.connection() as connection:
            cursor = connection.cursor()
            try:
                cursor.executemany(
                    "INSERT INTO notification (user_id, kind, actor_id, message, link, tablet_slug, created_at) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    rows,
                )
            finally:
                cursor.close()

    def page(self, user_id: int, limit: int, before: int | None = None) -> list[dict]:
        """The user's notifications, newest first, one more than `limit` (to tell if there are more)."""
        query = (
            "SELECT n.id, n.kind, u.username AS actor, n.message, n.link, n.tablet_slug, n.created_at, n.read_at "
            "FROM notification n LEFT JOIN `user` u ON u.id = n.actor_id WHERE n.user_id = %s"
        )
        params: tuple = (user_id,)
        if before is not None:
            query += " AND n.id < %s"
            params += (before,)
        return self._rows(query + " ORDER BY n.id DESC LIMIT %s", params + (limit + 1,))

    def unread(self, user_id: int) -> int:
        rows = self._rows(
            "SELECT COUNT(*) AS n FROM notification WHERE user_id = %s AND read_at IS NULL",
            (user_id,),
        )
        return int(rows[0]["n"]) if rows else 0

    def mark_read(self, user_id: int, ids: list[int] | None) -> None:
        """Mark the given notifications read, or all of the user's when `ids` is None."""
        query = "UPDATE notification SET read_at = %s WHERE user_id = %s AND read_at IS NULL"
        params: tuple = (_now(), user_id)
        if ids is not None:
            if not ids:
                return
            query += f" AND id IN ({', '.join(['%s'] * len(ids))})"
            params += tuple(ids)
        self._rows(query, params, fetch=False)

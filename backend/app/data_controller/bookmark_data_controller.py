"""A user's bookmarked tablets (scholars' workbench, story K)."""

from datetime import datetime, timezone

from backend.app.data_controller.data_controller import DataController


class BookmarkDataController(DataController):
    def bookmarks(self, user_id: int) -> list[str]:
        with self.connection() as connection:
            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute(
                    "SELECT tablet_slug FROM tablet_bookmark WHERE user_id = %s "
                    "ORDER BY created_at DESC, tablet_slug",
                    (user_id,),
                )
                return [row["tablet_slug"] for row in cursor.fetchall()]
            finally:
                cursor.close()

    def add(self, user_id: int, slug: str) -> None:
        with self.connection() as connection:
            cursor = connection.cursor()
            try:
                cursor.execute(
                    "INSERT INTO tablet_bookmark (user_id, tablet_slug, created_at) VALUES (%s, %s, %s) "
                    "ON DUPLICATE KEY UPDATE tablet_slug = tablet_slug",
                    (user_id, slug, datetime.now(timezone.utc).replace(tzinfo=None)),
                )
            finally:
                cursor.close()

    def remove(self, user_id: int, slug: str) -> None:
        with self.connection() as connection:
            cursor = connection.cursor()
            try:
                cursor.execute(
                    "DELETE FROM tablet_bookmark WHERE user_id = %s AND tablet_slug = %s",
                    (user_id, slug),
                )
            finally:
                cursor.close()

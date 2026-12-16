"""Discussions whose comments mention a glyph, an edition release or a sign (story L)."""

from backend.app.data_controller.data_controller import DataController


class LinkDataController(DataController):
    def linked(self, key: str, limit: int) -> list[dict]:
        """Discussions with a comment that mentions `key` (the token's destination), newest first."""
        pattern = "%](" + key.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + ")%"
        with self.connection() as connection:
            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute(
                    "SELECT d.id, d.title, u.username AS author, MAX(c.created_at) AS mentioned_at "
                    "FROM community_comment c JOIN community_discussion d ON d.id = c.discussion_id "
                    "JOIN `user` u ON u.id = d.author_id WHERE c.body LIKE %s "
                    "GROUP BY d.id, d.title, u.username ORDER BY mentioned_at DESC LIMIT %s",
                    (pattern, limit),
                )
                return cursor.fetchall()
            finally:
                cursor.close()

"""Corrected copies and their boxes, read for the training-data export (#87, #98)."""

from backend.app.auth import reviewer_from_env
from backend.app.data_controller.data_controller import DataController


class ExportDataController(DataController):
    def copies(self, everyone: bool = False) -> list[dict]:
        """Corrected copies with their image key and boxes that are not deleted: by trusted owners
        (admins and reviewers) only, unless `everyone`."""
        with self.connection() as connection:
            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute(
                    "SELECT s.id, s.owner_id, s.analysis_id, s.tablet_slug, s.start, s.width, s.height, s.version, "
                    "s.updated_at, a.filename, i.storage_key, a.format, u.username AS owner_username, u.is_admin, u.is_reviewer "
                    "FROM box_set s JOIN `user` u ON u.id = s.owner_id "
                    "LEFT JOIN analysis a ON a.id = s.analysis_id LEFT JOIN analysis_image i ON i.analysis_id = a.id "
                    "ORDER BY s.id"
                )
                copies = cursor.fetchall()
                cursor.execute(
                    "SELECT set_id, id, x, y, w, h, sign, origin, original_x, original_y, original_w, original_h, "
                    "model_sign FROM box WHERE deleted = FALSE ORDER BY set_id, id"
                )
                boxes = cursor.fetchall()
            finally:
                cursor.close()
        for copy in copies:
            admin, reviewer, username = (
                copy.pop("is_admin"),
                copy.pop("is_reviewer"),
                copy.pop("owner_username"),
            )
            copy["owner_trusted"] = bool(admin or reviewer or reviewer_from_env(username or ""))
        if not everyone:
            copies = [copy for copy in copies if copy["owner_trusted"]]
        by_copy: dict[int, list[dict]] = {}
        for box in boxes:
            by_copy.setdefault(box["set_id"], []).append(box)
        for copy in copies:
            copy["boxes"] = by_copy.get(copy["id"], [])
        return copies

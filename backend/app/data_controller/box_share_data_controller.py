"""SQL for sharing corrected copies (#84): with named people at a level, or with everyone.
Whether a user may open a copy is BoxSetDataController.share_of and services/box_sets.access."""

from datetime import datetime, timezone

from mysql.connector.errorcode import ER_NO_REFERENCED_ROW_2
from mysql.connector.errors import IntegrityError

from backend.app.data_controller.data_controller import DataController


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class BoxShareDataController(DataController):
    def shares(self, set_id: int) -> list[dict]:
        return self._rows(
            "SELECT sh.user_id, u.username, sh.permission, sh.created_at FROM box_set_share sh "
            "JOIN `user` u ON u.id = sh.user_id WHERE sh.set_id = %s ORDER BY u.username",
            (set_id,),
        )

    def set_share(self, set_id: int, user_id: int, permission: str, granted_by: int) -> bool:
        """Share the copy with a user, or change their level. False when there is no such user."""
        try:
            self._rows(
                "INSERT INTO box_set_share (set_id, user_id, permission, granted_by, created_at) VALUES (%s, %s, %s, %s, %s) "
                "ON DUPLICATE KEY UPDATE permission = VALUES(permission), granted_by = VALUES(granted_by)",
                (set_id, user_id, permission, granted_by, _now()),
                fetch=False,
            )
        except IntegrityError as error:
            if error.errno == ER_NO_REFERENCED_ROW_2:
                return False
            raise
        return True

    def remove_share(self, set_id: int, user_id: int) -> None:
        self._rows(
            "DELETE FROM box_set_share WHERE set_id = %s AND user_id = %s",
            (set_id, user_id),
            fetch=False,
        )

    def set_everyone(self, set_id: int, level: str) -> None:
        self._rows("UPDATE box_set SET everyone = %s WHERE id = %s", (level, set_id), fetch=False)

    def shared_with(self, user_id: int, limit: int) -> list[dict]:
        """Other people's copies the user can open: shared with them, or with everyone. Newest change first."""
        return self._rows(
            "SELECT s.id, u.username AS owner, s.analysis_id, s.tablet_slug, a.filename, s.everyone, "
            "sh.permission AS share, s.updated_at FROM box_set s JOIN `user` u ON u.id = s.owner_id "
            "LEFT JOIN analysis a ON a.id = s.analysis_id "
            "LEFT JOIN box_set_share sh ON sh.set_id = s.id AND sh.user_id = %s "
            "WHERE s.owner_id <> %s AND (sh.user_id IS NOT NULL OR s.everyone <> 'none') "
            "ORDER BY s.updated_at DESC, s.id DESC LIMIT %s",
            (user_id, user_id, limit),
        )

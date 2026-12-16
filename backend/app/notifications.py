"""Notifications (scholars' workbench, story I): a short message and a link for the people a change
concerns, shown under the bell in the top bar.

Write paths call `notify(...)` after their change succeeded. A notification is never worth failing
the change for, so a failure here is logged and swallowed. The actor is never notified of their
own action. Tests swap `SINK` for an in-memory recorder (backend/tests/conftest.py).
"""

import logging
from datetime import datetime, timezone

from backend.app.data_controller.notification_data_controller import NotificationDataController

log = logging.getLogger(__name__)
KINDS = ("share", "comment", "mention", "vote", "override", "merge", "voting_rights")
MAX_MESSAGE = 300


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def tablet_name(slug: str | None) -> str:
    return slug.replace("-", " ") if slug else "a tablet"


def copy_name(record: dict) -> str:
    """How a message names a copy: "the copy “Mine” of HT 13", "a copy of HT 13", "a copy of photo.png"."""
    of = (
        tablet_name(record.get("tablet_slug"))
        if record.get("tablet_slug")
        else record.get("filename") or "an upload"
    )
    what = "edition" if record.get("kind") == "edition" else "copy"
    return (
        f"the {what} “{record['title']}” of {of}"
        if record.get("title")
        else f"{'an' if what == 'edition' else 'a'} {what} of {of}"
    )


def quote(text: str, length: int = 80) -> str:
    text = " ".join(text.split())
    return f"“{text[:length]}{'…' if len(text) > length else ''}”"


SINK = None  # tests set an in-memory recorder; None means the database


def notify(
    user_ids,
    kind: str,
    actor_id: int | None,
    message: str,
    link: str | None = None,
    tablet: str | None = None,
) -> None:
    """Tell these users about a change, except the actor. Never raises."""
    targets = sorted(
        {int(user_id) for user_id in user_ids if user_id is not None and user_id != actor_id}
    )
    if not targets:
        return
    assert kind in KINDS, kind
    stamp = _now()
    rows = [
        (user_id, kind, actor_id, message[:MAX_MESSAGE], link, tablet, stamp) for user_id in targets
    ]
    try:
        (SINK or NotificationDataController()).add(rows)
    except Exception:  # noqa: BLE001  (a notification must never fail the change that caused it)
        log.warning("Could not save %d notification(s) of kind %s", len(rows), kind, exc_info=True)

"""Bring an existing database up to date, and record which migrations it has had.

    python -m backend.app.database.migrate status     # which migrations are applied, which pending
    python -m backend.app.database.migrate apply      # run the pending ones, in order
    python -m backend.app.database.migrate baseline   # mark an up-to-date database as tracked

It uses the database the backend uses (MYSQL_* in .env, see backend/app/settings.py).

A new database needs none of this: init.sql creates the whole schema and records every migration
below as applied. An existing database without the schema_migration table cannot say which
migrations it already has, and some of the older ones (075's ADD INDEX, for example) fail when
run twice, so `apply` refuses it: if it matches init.sql, run `baseline` once, otherwise apply
the missing files by hand as before and then run `baseline`.

fix-29/fix_29.sql is not a migration: it deletes duplicate accounts and is run by hand, once.
"""

import sys
from pathlib import Path

import mysql.connector

from backend.app.settings import settings

HERE = Path(__file__).resolve().parent

# In the order they must run. init.sql records the same names, and a test checks both lists
# against the files on disk.
MIGRATIONS = (
    "migration-17/017_history.sql",
    "migration-52/052_sign_correction.sql",
    "migration-53/053_glyph_annotations.sql",
    "migration-60/060-migration.sql",
    "migration-60/061-community.sql",
    "migration-60/074-symbol-discussions.sql",
    "migration-60/075-community-pagination.sql",
    "migration-60/076-community-votes.sql",
    "migration-80/080_user_roles.sql",
    "migration-83/083_box_sets.sql",
    "migration-84/084_box_set_sharing.sql",
    "migration-86/086_box_comments.sql",
    "migration-workbench/201_box_set_versions.sql",
    "migration-workbench/202_box_set_editions.sql",
    "migration-workbench/203_edition_releases_votes.sql",
    "migration-workbench/204_glyph_seen.sql",
    "migration-workbench/205_box_marks.sql",
    "migration-workbench/206_tablet_bookmarks.sql",
    "migration-workbench/207_notifications.sql",
)

TRACKING_TABLE = """
CREATE TABLE IF NOT EXISTS schema_migration (
    name VARCHAR(100) CHARACTER SET ascii COLLATE ascii_bin NOT NULL PRIMARY KEY,
    applied_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB
"""


class Untracked(Exception):
    """The database has no schema_migration table, so its migrations are unknown."""


def statements(sql: str) -> list[str]:
    """The statements of a SQL file, without comments. Splits on semicolons outside quotes and
    comments (the migrations define no procedures, so no DELIMITER). `USE` statements are left
    out: the runner works on the configured database, whatever its name."""
    found, current, i, quote = [], [], 0, None
    while i < len(sql):
        char = sql[i]
        if quote:
            current.append(char)
            if char == "\\" and i + 1 < len(sql):
                current.append(sql[i + 1])
                i += 1
            elif char == quote:
                quote = None
        elif char in "'\"`":
            quote = char
            current.append(char)
        elif sql.startswith("--", i) or char == "#":
            i = sql.find("\n", i)
            if i == -1:
                break
            current.append("\n")
        elif sql.startswith("/*", i):
            end = sql.find("*/", i + 2)
            i = len(sql) if end == -1 else end + 1
        elif char == ";":
            found.append("".join(current).strip())
            current = []
        else:
            current.append(char)
        i += 1
    found.append("".join(current).strip())
    return [s for s in found if s and not s.upper().startswith("USE ")]


def _connect():
    return mysql.connector.connect(**settings.mysql, connection_timeout=5)


def _tracked(cursor) -> bool:
    cursor.execute(
        "SELECT COUNT(*) FROM information_schema.TABLES "
        "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'schema_migration'"
    )
    return cursor.fetchone()[0] > 0


def applied(cursor) -> set[str]:
    if not _tracked(cursor):
        raise Untracked
    cursor.execute("SELECT name FROM schema_migration")
    return {name for (name,) in cursor.fetchall()}


def pending(cursor) -> list[str]:
    done = applied(cursor)
    return [name for name in MIGRATIONS if name not in done]


def run(cursor, name: str) -> None:
    """Run one migration file and record it. MySQL commits each DDL statement on its own, so a
    failure part-way leaves the earlier statements applied and the migration unrecorded."""
    for statement in statements((HERE / name).read_text(encoding="utf-8")):
        cursor.execute(statement)
        if cursor.with_rows:
            rows = cursor.fetchall()
            if rows:  # a report (074 lists the titles to rename before it can continue)
                print(f"  {name} reports: {rows}")
    cursor.execute("INSERT INTO schema_migration (name) VALUES (%s)", (name,))


def apply(cursor) -> list[str]:
    todo = pending(cursor)
    for name in todo:
        print(f"Applying {name}")
        run(cursor, name)
    return todo


def baseline(cursor) -> None:
    cursor.execute(TRACKING_TABLE)
    cursor.executemany(
        "INSERT IGNORE INTO schema_migration (name) VALUES (%s)", [(name,) for name in MIGRATIONS]
    )


def main(argv: list[str]) -> int:
    command = argv[1] if len(argv) > 1 else "status"
    if command not in ("status", "apply", "baseline"):
        print(__doc__)
        return 2
    connection = _connect()
    connection.autocommit = True
    cursor = connection.cursor()
    try:
        if command == "baseline":
            baseline(cursor)
            print(f"Recorded all {len(MIGRATIONS)} migrations as applied.")
        elif command == "apply":
            done = apply(cursor)
            print(f"Applied {len(done)} migration(s)." if done else "Already up to date.")
        else:
            todo = pending(cursor)
            print(f"{len(MIGRATIONS) - len(todo)} applied, {len(todo)} pending.")
            for name in todo:
                print(f"  pending: {name}")
    except Untracked:
        print(
            "This database does not record its migrations (no schema_migration table).\n"
            "If its tables match init.sql, run: python -m backend.app.database.migrate baseline\n"
            "Otherwise apply the missing migration files by hand first, then run baseline."
        )
        return 1
    finally:
        cursor.close()
        connection.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

"""The migration runner (backend/app/database/migrate.py)."""

import os
import re

import pytest

from backend.app.database import migrate
from backend.app.database.migrate import HERE, MIGRATIONS, statements


def test_every_migration_file_is_listed_once_in_order():
    on_disk = {
        str(path.relative_to(HERE))
        for path in HERE.rglob("*.sql")
        if path.name not in ("init.sql", "fix_29.sql")
    }
    assert set(MIGRATIONS) == on_disk
    assert len(MIGRATIONS) == len(set(MIGRATIONS))
    numbers = [int(re.match(r"\d+", name.split("/")[1]).group()) for name in MIGRATIONS]
    assert numbers == sorted(numbers)


def test_a_new_database_records_every_migration():
    sql = (HERE / "init.sql").read_text()
    block = sql[sql.index("INSERT IGNORE INTO schema_migration") :]
    assert tuple(re.findall(r"\('([^']+\.sql)'\)", block)) == MIGRATIONS


def test_statements_split_outside_quotes_and_comments():
    sql = """USE ase3;
-- a comment; with a semicolon
SET @x = IF(1, 'ALTER TABLE t ADD c INT; -- not a comment', "DO 0");  # trailing; comment
/* block; comment */ PREPARE s FROM @x;
CREATE TABLE `odd;name` (id INT)"""
    assert statements(sql) == [
        "SET @x = IF(1, 'ALTER TABLE t ADD c INT; -- not a comment', \"DO 0\")",
        "PREPARE s FROM @x",
        "CREATE TABLE `odd;name` (id INT)",
    ]


def test_every_migration_splits_into_statements():
    for name in MIGRATIONS:
        found = statements((HERE / name).read_text())
        assert found and all(not s.endswith(";") for s in found), name


@pytest.mark.mysql
@pytest.mark.skipif(os.getenv("RUN_MYSQL_TESTS") != "1", reason="Set RUN_MYSQL_TESTS=1")
def test_a_database_from_init_sql_is_up_to_date_and_apply_reruns_a_missing_one():
    connection = migrate._connect()
    connection.autocommit = True
    cursor = connection.cursor()
    last = MIGRATIONS[-1]  # 207: CREATE TABLE IF NOT EXISTS, so running it again is harmless
    try:
        assert migrate.pending(cursor) == []
        cursor.execute("DELETE FROM schema_migration WHERE name = %s", (last,))
        assert migrate.pending(cursor) == [last]
        assert migrate.apply(cursor) == [last]
        assert migrate.pending(cursor) == []
    finally:
        cursor.execute("INSERT IGNORE INTO schema_migration (name) VALUES (%s)", (last,))
        cursor.close()
        connection.close()

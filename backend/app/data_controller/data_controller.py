from contextlib import contextmanager
from typing import Iterator

import mysql.connector
from mysql.connector.connection import MySQLConnection
from backend.app.settings import settings


class DataController:
    """
    Base class responsible for opening/closing MySQL connections.
    """

    def __init__(self) -> None:
        self.config = {**settings.mysql, "connection_timeout": 5}

    @contextmanager
    def connection(self) -> Iterator[MySQLConnection]:
        connection = mysql.connector.connect(**self.config)
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _rows(self, query: str, params: tuple, fetch: bool = True) -> list[dict]:
        """Run one statement on its own connection; its rows as dicts, or [] when not fetching."""
        with self.connection() as connection:
            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute(query, params)
                return cursor.fetchall() if fetch else []
            finally:
                cursor.close()

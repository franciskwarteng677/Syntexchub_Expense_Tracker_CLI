"""SQLite setup and connection management for the expense tracker."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


class DatabaseManager:
    """Create the database schema and provide safe short-lived connections."""

    def __init__(self, db_path: str | Path = "expense_tracker.db") -> None:
        """Initialize the database file and create its table when necessary."""

        self.db_path = Path(db_path)
        parent = self.db_path.parent
        if parent != Path("."):
            parent.mkdir(parents=True, exist_ok=True)
        self.initialize_database()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Yield a row-enabled connection with automatic commit or rollback."""

        connection = sqlite3.connect(str(self.db_path), timeout=10)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize_database(self) -> None:
        """Create the required transactions table and useful query indexes."""

        schema = """
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                transaction_date TEXT NOT NULL,
                transaction_type TEXT NOT NULL
                    CHECK (transaction_type IN ('Income', 'Expense')),
                category TEXT NOT NULL CHECK (length(trim(category)) > 0),
                description TEXT NOT NULL CHECK (length(trim(description)) > 0),
                amount REAL NOT NULL CHECK (amount > 0),
                created_at TEXT NOT NULL DEFAULT (
                    strftime('%Y-%m-%d %H:%M:%S', 'now')
                )
            )
        """
        with self.connection() as connection:
            connection.execute(schema)
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_transactions_date "
                "ON transactions (transaction_date)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_transactions_type "
                "ON transactions (transaction_type)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_transactions_category "
                "ON transactions (category)"
            )

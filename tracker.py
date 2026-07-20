"""Business logic, validation, and queries for the expense tracker."""

from __future__ import annotations

import math
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from database import DatabaseManager


Amount = int | float | Decimal | str


class ValidationError(ValueError):
    """Raised when transaction input does not satisfy application rules."""


class ExpenseTracker:
    """Validate and manage income and expense transactions in SQLite."""

    VALID_TRANSACTION_TYPES = {
        "income": "Income",
        "expense": "Expense",
    }

    def __init__(
        self,
        db_path: str | Path = "expense_tracker.db",
        database: DatabaseManager | None = None,
    ) -> None:
        """Create a tracker backed by *db_path* or an injected database manager."""

        self.database = database or DatabaseManager(db_path)

    @classmethod
    def validate_transaction_type(cls, value: Any) -> str:
        """Return a canonical transaction type or raise ``ValidationError``."""

        if not isinstance(value, str):
            raise ValidationError("Transaction type must be Income or Expense.")
        canonical = cls.VALID_TRANSACTION_TYPES.get(value.strip().lower())
        if canonical is None:
            raise ValidationError("Transaction type must be Income or Expense.")
        return canonical

    @staticmethod
    def validate_date(value: Any) -> str:
        """Return an exact ``YYYY-MM-DD`` date or raise ``ValidationError``."""

        if not isinstance(value, str):
            raise ValidationError("Date must use YYYY-MM-DD format.")
        cleaned = value.strip()
        try:
            parsed = datetime.strptime(cleaned, "%Y-%m-%d")
        except ValueError as exc:
            raise ValidationError("Date must be a real date in YYYY-MM-DD format.") from exc
        if parsed.strftime("%Y-%m-%d") != cleaned:
            raise ValidationError("Date must use YYYY-MM-DD format.")
        return cleaned

    @staticmethod
    def validate_month(value: Any) -> str:
        """Return an exact ``YYYY-MM`` value or raise ``ValidationError``."""

        if not isinstance(value, str):
            raise ValidationError("Month must use YYYY-MM format.")
        cleaned = value.strip()
        try:
            parsed = datetime.strptime(cleaned, "%Y-%m")
        except ValueError as exc:
            raise ValidationError("Month must be a real month in YYYY-MM format.") from exc
        if parsed.strftime("%Y-%m") != cleaned:
            raise ValidationError("Month must use YYYY-MM format.")
        return cleaned

    @staticmethod
    def validate_text(value: Any, field_name: str) -> str:
        """Trim and validate a required text field."""

        if not isinstance(value, str) or not value.strip():
            raise ValidationError(f"{field_name} cannot be empty.")
        return value.strip()

    @staticmethod
    def validate_amount(value: Any) -> float:
        """Return a positive, finite amount suitable for SQLite storage."""

        if isinstance(value, bool):
            raise ValidationError("Amount must be a positive number.")
        try:
            amount = Decimal(str(value))
        except (InvalidOperation, ValueError, TypeError) as exc:
            raise ValidationError("Amount must be a valid number.") from exc
        if not amount.is_finite() or not math.isfinite(float(amount)):
            raise ValidationError("Amount must be a finite number.")
        if amount <= 0:
            raise ValidationError("Amount must be greater than zero.")
        return float(amount)

    @staticmethod
    def _validate_transaction_id(value: Any) -> int:
        """Validate a positive integer transaction identifier."""

        if isinstance(value, bool):
            raise ValidationError("Transaction ID must be a positive whole number.")
        try:
            transaction_id = int(value)
        except (TypeError, ValueError) as exc:
            raise ValidationError(
                "Transaction ID must be a positive whole number."
            ) from exc
        if transaction_id <= 0 or str(transaction_id) != str(value).strip():
            raise ValidationError("Transaction ID must be a positive whole number.")
        return transaction_id

    @staticmethod
    def _escape_like(value: str) -> str:
        """Escape SQL LIKE wildcards so user text is matched literally."""

        return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    @staticmethod
    def _row_to_dict(row: Any) -> dict[str, Any]:
        """Convert a SQLite row into a regular mapping for callers."""

        return dict(row)

    def add_transaction(
        self,
        transaction_type: str,
        transaction_date: str,
        category: str,
        description: str,
        amount: Amount,
    ) -> int:
        """Validate and persist an income or expense, returning its new ID."""

        canonical_type = self.validate_transaction_type(transaction_type)
        valid_date = self.validate_date(transaction_date)
        valid_category = self.validate_text(category, "Category")
        valid_description = self.validate_text(description, "Description")
        valid_amount = self.validate_amount(amount)

        query = """
            INSERT INTO transactions (
                transaction_date, transaction_type, category, description, amount
            ) VALUES (?, ?, ?, ?, ?)
        """
        with self.database.connection() as connection:
            cursor = connection.execute(
                query,
                (
                    valid_date,
                    canonical_type,
                    valid_category,
                    valid_description,
                    valid_amount,
                ),
            )
            return int(cursor.lastrowid)

    def add_income(
        self,
        transaction_date: str,
        category: str,
        description: str,
        amount: Amount,
    ) -> int:
        """Add an income transaction."""

        return self.add_transaction(
            "Income", transaction_date, category, description, amount
        )

    def add_expense(
        self,
        transaction_date: str,
        category: str,
        description: str,
        amount: Amount,
    ) -> int:
        """Add an expense transaction."""

        return self.add_transaction(
            "Expense", transaction_date, category, description, amount
        )

    def get_all_transactions(self) -> list[dict[str, Any]]:
        """Return every transaction, newest transaction date first."""

        query = """
            SELECT id, transaction_date, transaction_type, category,
                   description, amount, created_at
            FROM transactions
            ORDER BY transaction_date DESC, id DESC
        """
        with self.database.connection() as connection:
            rows = connection.execute(query).fetchall()
        return [self._row_to_dict(row) for row in rows]

    def get_transaction(self, transaction_id: int) -> dict[str, Any] | None:
        """Return one transaction by ID, or ``None`` when it does not exist."""

        valid_id = self._validate_transaction_id(transaction_id)
        query = """
            SELECT id, transaction_date, transaction_type, category,
                   description, amount, created_at
            FROM transactions
            WHERE id = ?
        """
        with self.database.connection() as connection:
            row = connection.execute(query, (valid_id,)).fetchone()
        return self._row_to_dict(row) if row is not None else None

    def filter_transactions(
        self,
        transaction_type: str | None = None,
        category: str | None = None,
        month: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        keyword: str | None = None,
    ) -> list[dict[str, Any]]:
        """Return transactions matching any supplied, combinable filters."""

        clauses: list[str] = []
        parameters: list[Any] = []

        if transaction_type is not None:
            clauses.append("transaction_type = ?")
            parameters.append(self.validate_transaction_type(transaction_type))
        if category is not None:
            valid_category = self.validate_text(category, "Category filter")
            clauses.append("LOWER(category) LIKE LOWER(?) ESCAPE '\\'")
            parameters.append(f"%{self._escape_like(valid_category)}%")
        if month is not None:
            valid_month = self.validate_month(month)
            clauses.append("substr(transaction_date, 1, 7) = ?")
            parameters.append(valid_month)
        if start_date is not None:
            valid_start = self.validate_date(start_date)
            clauses.append("transaction_date >= ?")
            parameters.append(valid_start)
        else:
            valid_start = None
        if end_date is not None:
            valid_end = self.validate_date(end_date)
            clauses.append("transaction_date <= ?")
            parameters.append(valid_end)
        else:
            valid_end = None
        if valid_start is not None and valid_end is not None and valid_start > valid_end:
            raise ValidationError("Start date cannot be later than end date.")
        if keyword is not None:
            valid_keyword = self.validate_text(keyword, "Description keyword")
            clauses.append("LOWER(description) LIKE LOWER(?) ESCAPE '\\'")
            parameters.append(f"%{self._escape_like(valid_keyword)}%")

        query = """
            SELECT id, transaction_date, transaction_type, category,
                   description, amount, created_at
            FROM transactions
        """
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY transaction_date DESC, id DESC"

        with self.database.connection() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [self._row_to_dict(row) for row in rows]

    def update_transaction(
        self,
        transaction_id: int,
        *,
        transaction_date: str | None = None,
        transaction_type: str | None = None,
        category: str | None = None,
        description: str | None = None,
        amount: Amount | None = None,
    ) -> bool:
        """Validate and update supplied fields, preserving fields set to ``None``."""

        valid_id = self._validate_transaction_id(transaction_id)
        assignments: list[str] = []
        parameters: list[Any] = []

        if transaction_date is not None:
            assignments.append("transaction_date = ?")
            parameters.append(self.validate_date(transaction_date))
        if transaction_type is not None:
            assignments.append("transaction_type = ?")
            parameters.append(self.validate_transaction_type(transaction_type))
        if category is not None:
            assignments.append("category = ?")
            parameters.append(self.validate_text(category, "Category"))
        if description is not None:
            assignments.append("description = ?")
            parameters.append(self.validate_text(description, "Description"))
        if amount is not None:
            assignments.append("amount = ?")
            parameters.append(self.validate_amount(amount))

        if not assignments:
            return self.get_transaction(valid_id) is not None

        parameters.append(valid_id)
        query = f"UPDATE transactions SET {', '.join(assignments)} WHERE id = ?"
        with self.database.connection() as connection:
            cursor = connection.execute(query, parameters)
            return cursor.rowcount > 0

    def delete_transaction(self, transaction_id: int) -> bool:
        """Delete one transaction by ID and report whether a row was removed."""

        valid_id = self._validate_transaction_id(transaction_id)
        with self.database.connection() as connection:
            cursor = connection.execute(
                "DELETE FROM transactions WHERE id = ?", (valid_id,)
            )
            return cursor.rowcount > 0

    def get_financial_summary(self) -> dict[str, float | int]:
        """Return overall income, expense, balance, and count statistics."""

        query = """
            SELECT
                COALESCE(SUM(CASE WHEN transaction_type = 'Income'
                    THEN amount ELSE 0 END), 0) AS total_income,
                COALESCE(SUM(CASE WHEN transaction_type = 'Expense'
                    THEN amount ELSE 0 END), 0) AS total_expenses,
                COALESCE(SUM(CASE WHEN transaction_type = 'Income'
                    THEN 1 ELSE 0 END), 0)
                    AS income_count,
                COALESCE(SUM(CASE WHEN transaction_type = 'Expense'
                    THEN 1 ELSE 0 END), 0)
                    AS expense_count,
                COUNT(*) AS transaction_count
            FROM transactions
        """
        with self.database.connection() as connection:
            row = connection.execute(query).fetchone()

        total_income = float(row["total_income"])
        total_expenses = float(row["total_expenses"])
        return {
            "total_income": total_income,
            "total_expenses": total_expenses,
            "balance": total_income - total_expenses,
            "income_count": int(row["income_count"]),
            "expense_count": int(row["expense_count"]),
            "transaction_count": int(row["transaction_count"]),
        }

    def get_monthly_summary(self, year: int, month: int) -> dict[str, float | int]:
        """Return income, expenses, balance, and count for one calendar month."""

        if isinstance(year, bool) or isinstance(month, bool):
            raise ValidationError("Year and month must be whole numbers.")
        try:
            valid_year = int(year)
            valid_month = int(month)
        except (TypeError, ValueError) as exc:
            raise ValidationError("Year and month must be whole numbers.") from exc
        if not 1 <= valid_year <= 9999 or not 1 <= valid_month <= 12:
            raise ValidationError("Enter a valid year and a month from 1 to 12.")
        month_key = f"{valid_year:04d}-{valid_month:02d}"

        query = """
            SELECT
                COALESCE(SUM(CASE WHEN transaction_type = 'Income'
                    THEN amount ELSE 0 END), 0) AS total_income,
                COALESCE(SUM(CASE WHEN transaction_type = 'Expense'
                    THEN amount ELSE 0 END), 0) AS total_expenses,
                COUNT(*) AS transaction_count
            FROM transactions
            WHERE substr(transaction_date, 1, 7) = ?
        """
        with self.database.connection() as connection:
            row = connection.execute(query, (month_key,)).fetchone()
        total_income = float(row["total_income"])
        total_expenses = float(row["total_expenses"])
        return {
            "total_income": total_income,
            "total_expenses": total_expenses,
            "balance": total_income - total_expenses,
            "transaction_count": int(row["transaction_count"]),
        }

    def get_category_summary(self) -> list[dict[str, float | str]]:
        """Group expenses by category and calculate each share of spending."""

        query = """
            SELECT category, SUM(amount) AS total
            FROM transactions
            WHERE transaction_type = 'Expense'
            GROUP BY category
            ORDER BY total DESC, category COLLATE NOCASE ASC
        """
        with self.database.connection() as connection:
            rows = connection.execute(query).fetchall()

        total_expenses = sum(float(row["total"]) for row in rows)
        return [
            {
                "category": str(row["category"]),
                "total": float(row["total"]),
                "percentage": (
                    float(row["total"]) / total_expenses * 100
                    if total_expenses
                    else 0.0
                ),
            }
            for row in rows
        ]

    def seed_sample_data(self) -> int:
        """Optionally add fictional examples, but only to an empty database."""

        samples = (
            (
                "2026-01-05",
                "Income",
                "Internship Stipend",
                "Fictional learning stipend",
                1800.00,
            ),
            (
                "2026-01-06",
                "Expense",
                "Transport",
                "Fictional monthly bus pass",
                120.00,
            ),
            (
                "2026-01-08",
                "Expense",
                "Food",
                "Fictional practice groceries",
                240.50,
            ),
        )

        validated = [
            (
                self.validate_date(transaction_date),
                self.validate_transaction_type(transaction_type),
                self.validate_text(category, "Category"),
                self.validate_text(description, "Description"),
                self.validate_amount(amount),
            )
            for transaction_date, transaction_type, category, description, amount
            in samples
        ]
        with self.database.connection() as connection:
            current_count = int(
                connection.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
            )
            if current_count:
                return 0
            connection.executemany(
                """
                    INSERT INTO transactions (
                        transaction_date, transaction_type, category,
                        description, amount
                    ) VALUES (?, ?, ?, ?, ?)
                """,
                validated,
            )
        return len(validated)

    def close(self) -> None:
        """Retain a friendly cleanup API; connections are already short-lived."""

        return None

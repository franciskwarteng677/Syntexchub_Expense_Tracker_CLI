"""Unit tests for the expense tracker business logic.

Every test receives its own uniquely named temporary SQLite database file.
The application's real ``expense_tracker.db`` is fingerprinted before each test
and verified afterward so accidental writes cannot go unnoticed.
"""

from __future__ import annotations

import hashlib
import math
import os
import tempfile
import unittest
from pathlib import Path
from typing import Any

from tracker import ExpenseTracker, ValidationError


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REAL_DATABASE = PROJECT_ROOT / "expense_tracker.db"


def _database_fingerprint(path: Path) -> tuple[bool, str | None]:
    """Return whether *path* exists and its SHA-256 digest when it does."""

    if not path.exists():
        return False, None
    return True, hashlib.sha256(path.read_bytes()).hexdigest()


def _field(record: Any, name: str) -> Any:
    """Read a named value from a mapping, sqlite row, or record object."""

    try:
        return record[name]
    except (KeyError, TypeError):
        return getattr(record, name)


class ExpenseTrackerTests(unittest.TestCase):
    """Exercise transaction behavior without touching application data."""

    def setUp(self) -> None:
        self.real_database_before = _database_fingerprint(REAL_DATABASE)
        # Put only the disposable database file in the existing tests folder.
        # This avoids Windows ACL issues that can affect newly created temporary
        # directories while keeping every test database fully isolated.
        descriptor, database_name = tempfile.mkstemp(
            prefix="test_expense_tracker_",
            suffix=".db",
            dir=PROJECT_ROOT / "tests",
        )
        os.close(descriptor)
        self.test_database = Path(database_name)
        self.addCleanup(self._remove_test_database)
        self.tracker = ExpenseTracker(db_path=self.test_database)

        close = getattr(self.tracker, "close", None)
        if callable(close):
            self.addCleanup(close)

        self.assertTrue(self.test_database.exists())
        self.assertNotEqual(self.test_database.resolve(), REAL_DATABASE.resolve())

    def _remove_test_database(self) -> None:
        """Remove the temporary SQLite database and any transient sidecar files."""

        for suffix in ("", "-journal", "-shm", "-wal"):
            Path(f"{self.test_database}{suffix}").unlink(missing_ok=True)

    def tearDown(self) -> None:
        self.assertEqual(
            _database_fingerprint(REAL_DATABASE),
            self.real_database_before,
            "Tests must not create or modify the real expense_tracker.db",
        )

    def _seed_filter_records(self) -> dict[str, int]:
        """Insert a small, entirely fictional dataset used by filter tests."""

        return {
            "january_income": self.tracker.add_income(
                "2026-01-05", "Salary", "Fictional January salary", 5_000
            ),
            "january_expense": self.tracker.add_expense(
                "2026-01-10", "Food and Dining", "Fictional market groceries", "250.50"
            ),
            "february_expense": self.tracker.add_expense(
                "2026-02-03", "Utilities", "Fictional electricity bill", 120
            ),
            "february_income": self.tracker.add_income(
                "2026-02-15", "Freelance", "Fictional design project", 800
            ),
        }

    def test_add_income(self) -> None:
        transaction_id = self.tracker.add_income(
            "2026-03-01", "Internship Stipend", "Fictional monthly stipend", "1800.75"
        )

        self.assertIsInstance(transaction_id, int)
        rows = self.tracker.filter_transactions(transaction_type="income")
        self.assertEqual(len(rows), 1)
        self.assertEqual(_field(rows[0], "id"), transaction_id)
        self.assertEqual(_field(rows[0], "transaction_type"), "Income")
        self.assertAlmostEqual(float(_field(rows[0], "amount")), 1800.75)

    def test_add_expense(self) -> None:
        transaction_id = self.tracker.add_expense(
            "2026-03-02", "Transport", "Fictional bus fare", 25.50
        )

        self.assertIsInstance(transaction_id, int)
        rows = self.tracker.filter_transactions(transaction_type="EXPENSE")
        self.assertEqual(len(rows), 1)
        self.assertEqual(_field(rows[0], "id"), transaction_id)
        self.assertEqual(_field(rows[0], "category"), "Transport")
        self.assertEqual(_field(rows[0], "description"), "Fictional bus fare")

    def test_financial_summary_calculations(self) -> None:
        self.tracker.add_income("2026-04-01", "Salary", "Fictional salary", 3_000)
        self.tracker.add_income("2026-04-03", "Gift", "Fictional cash gift", 200)
        self.tracker.add_expense("2026-04-05", "Food", "Fictional groceries", 350)
        self.tracker.add_expense("2026-04-06", "Transport", "Fictional taxi", 50)

        summary = self.tracker.get_financial_summary()

        self.assertAlmostEqual(float(summary["total_income"]), 3_200.00)
        self.assertAlmostEqual(float(summary["total_expenses"]), 400.00)
        self.assertAlmostEqual(float(summary["balance"]), 2_800.00)
        self.assertEqual(summary["income_count"], 2)
        self.assertEqual(summary["expense_count"], 2)
        self.assertEqual(summary["transaction_count"], 4)

    def test_update_transaction(self) -> None:
        transaction_id = self.tracker.add_expense(
            "2026-05-01", "Transport", "Fictional bus ticket", 20
        )

        updated = self.tracker.update_transaction(
            transaction_id,
            transaction_date="2026-05-02",
            transaction_type="expense",
            category="Education",
            description="Fictional Python textbook",
            amount="95.50",
        )

        self.assertTrue(updated)
        matches = [
            row
            for row in self.tracker.filter_transactions()
            if _field(row, "id") == transaction_id
        ]
        self.assertEqual(len(matches), 1)
        record = matches[0]
        self.assertEqual(_field(record, "transaction_date"), "2026-05-02")
        self.assertEqual(_field(record, "transaction_type"), "Expense")
        self.assertEqual(_field(record, "category"), "Education")
        self.assertEqual(_field(record, "description"), "Fictional Python textbook")
        self.assertAlmostEqual(float(_field(record, "amount")), 95.50)

    def test_invalid_update_is_rejected_and_original_record_is_preserved(self) -> None:
        transaction_id = self.tracker.add_expense(
            "2026-05-01", "Transport", "Fictional bus ticket", 20
        )

        with self.assertRaises(ValidationError):
            self.tracker.update_transaction(transaction_id, amount=0)

        record = self.tracker.filter_transactions()[0]
        self.assertAlmostEqual(float(_field(record, "amount")), 20.00)

    def test_partial_update_preserves_omitted_fields(self) -> None:
        transaction_id = self.tracker.add_income(
            "2026-05-10", "Freelance", "Fictional design draft", 400
        )

        self.assertTrue(
            self.tracker.update_transaction(
                transaction_id, description="Fictional completed design"
            )
        )

        record = self.tracker.filter_transactions()[0]
        self.assertEqual(_field(record, "transaction_date"), "2026-05-10")
        self.assertEqual(_field(record, "transaction_type"), "Income")
        self.assertEqual(_field(record, "category"), "Freelance")
        self.assertEqual(_field(record, "description"), "Fictional completed design")
        self.assertAlmostEqual(float(_field(record, "amount")), 400.00)

    def test_delete_transaction(self) -> None:
        keep_id = self.tracker.add_income(
            "2026-06-01", "Salary", "Fictional salary", 2_500
        )
        delete_id = self.tracker.add_expense(
            "2026-06-02", "Utilities", "Fictional water bill", 75
        )

        self.assertTrue(self.tracker.delete_transaction(delete_id))
        remaining_ids = {
            _field(record, "id") for record in self.tracker.filter_transactions()
        }
        self.assertEqual(remaining_ids, {keep_id})
        self.assertFalse(self.tracker.delete_transaction(delete_id))

    def test_filter_by_transaction_type(self) -> None:
        ids = self._seed_filter_records()

        records = self.tracker.filter_transactions(transaction_type="eXpEnSe")

        self.assertEqual(
            {_field(record, "id") for record in records},
            {ids["january_expense"], ids["february_expense"]},
        )

    def test_filter_by_case_insensitive_partial_category(self) -> None:
        ids = self._seed_filter_records()

        partial = self.tracker.filter_transactions(category="dInInG")
        exact = self.tracker.filter_transactions(category="UTILITIES")

        self.assertEqual([_field(record, "id") for record in partial], [ids["january_expense"]])
        self.assertEqual([_field(record, "id") for record in exact], [ids["february_expense"]])

    def test_filter_by_month(self) -> None:
        ids = self._seed_filter_records()

        records = self.tracker.filter_transactions(month="2026-02")

        self.assertEqual(
            {_field(record, "id") for record in records},
            {ids["february_expense"], ids["february_income"]},
        )

    def test_filter_by_inclusive_date_range(self) -> None:
        ids = self._seed_filter_records()

        records = self.tracker.filter_transactions(
            start_date="2026-01-10", end_date="2026-02-03"
        )

        self.assertEqual(
            {_field(record, "id") for record in records},
            {ids["january_expense"], ids["february_expense"]},
        )

    def test_filter_by_case_insensitive_description_keyword(self) -> None:
        ids = self._seed_filter_records()

        records = self.tracker.filter_transactions(keyword="ELECTRICITY")

        self.assertEqual([_field(record, "id") for record in records], [ids["february_expense"]])

    def test_filters_can_be_combined(self) -> None:
        ids = self._seed_filter_records()

        records = self.tracker.filter_transactions(
            transaction_type="expense",
            category="food",
            month="2026-01",
            start_date="2026-01-01",
            end_date="2026-01-31",
            keyword="market",
        )

        self.assertEqual([_field(record, "id") for record in records], [ids["january_expense"]])

    def test_invalid_amounts_are_rejected(self) -> None:
        invalid_amounts = (0, -0.01, "not-a-number", math.nan, math.inf, -math.inf)

        for amount in invalid_amounts:
            with self.subTest(amount=amount):
                with self.assertRaises(ValidationError):
                    self.tracker.add_expense(
                        "2026-07-01", "Food", "Fictional lunch", amount
                    )

        self.assertEqual(self.tracker.filter_transactions(), [])

    def test_invalid_dates_and_blank_text_fields_are_rejected(self) -> None:
        invalid_cases = (
            ("2026-02-30", "Food", "Fictional lunch"),
            ("01-07-2026", "Food", "Fictional lunch"),
            ("2026-07-01", "   ", "Fictional lunch"),
            ("2026-07-01", "Food", "   "),
        )

        for transaction_date, category, description in invalid_cases:
            with self.subTest(
                transaction_date=transaction_date,
                category=category,
                description=description,
            ):
                with self.assertRaises(ValidationError):
                    self.tracker.add_expense(
                        transaction_date, category, description, 10
                    )

        self.assertEqual(self.tracker.filter_transactions(), [])


if __name__ == "__main__":
    unittest.main()

"""Interactive command-line interface for the Syntexchub Expense Tracker."""

from __future__ import annotations

import argparse
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from reports import ReportGenerator
from tracker import ExpenseTracker, ValidationError


CURRENCY = "GHS"
MENU_OPTIONS = (
    "Add Income",
    "Add Expense",
    "View All Transactions",
    "Search and Filter Transactions",
    "Update Transaction",
    "Delete Transaction",
    "View Financial Summary",
    "View Monthly Summary",
    "View Category Summary",
    "Export Transactions to CSV",
    "Export Transactions to Excel",
    "Generate Expense Chart",
    "Exit",
)


def format_currency(value: Any) -> str:
    """Return a value formatted as Ghanaian cedis."""

    return f"{CURRENCY} {float(value):,.2f}"


def _shorten(value: Any, width: int) -> str:
    """Shorten long console-table values without breaking the layout."""

    text = str(value)
    if len(text) <= width:
        return text
    return text[: max(0, width - 3)] + "..."


def display_transactions(transactions: Sequence[Mapping[str, Any]]) -> None:
    """Print transactions in a clean, fixed-width console table."""

    if not transactions:
        print("\nNo transactions found.")
        return

    headers = ("ID", "Date", "Type", "Category", "Description", "Amount")
    widths = (6, 12, 10, 18, 36, 18)
    separator = "+" + "+".join("-" * (width + 2) for width in widths) + "+"

    print()
    print(separator)
    print(
        "|"
        + "|".join(
            f" {header:<{width}} " for header, width in zip(headers, widths)
        )
        + "|"
    )
    print(separator)

    for transaction in transactions:
        values = (
            transaction["id"],
            transaction["transaction_date"],
            str(transaction["transaction_type"]).upper(),
            transaction["category"],
            transaction["description"],
            format_currency(transaction["amount"]),
        )
        cells: list[str] = []
        for index, (value, width) in enumerate(zip(values, widths)):
            shortened = _shorten(value, width)
            alignment = ">" if index in (0, 5) else "<"
            cells.append(f" {shortened:{alignment}{width}} ")
        print("|" + "|".join(cells) + "|")

    print(separator)
    print(f"Transactions shown: {len(transactions)}")


def _validated_date(value: str) -> str:
    """Validate and normalize an ISO ``YYYY-MM-DD`` date string."""

    try:
        parsed = datetime.strptime(value, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError("Enter a valid date in YYYY-MM-DD format.") from exc
    normalized = parsed.strftime("%Y-%m-%d")
    if value != normalized:
        raise ValueError("Enter a valid date in YYYY-MM-DD format.")
    return normalized


def _validated_month(value: str) -> str:
    """Validate and normalize a ``YYYY-MM`` month string."""

    try:
        parsed = datetime.strptime(value, "%Y-%m")
    except ValueError as exc:
        raise ValueError("Enter a valid month in YYYY-MM format.") from exc
    normalized = parsed.strftime("%Y-%m")
    if value != normalized:
        raise ValueError("Enter a valid month in YYYY-MM format.")
    return normalized


def _validated_amount(value: str) -> Decimal:
    """Validate a positive, finite monetary amount."""

    try:
        amount = Decimal(value)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("Amount must be a valid number.") from exc
    if not amount.is_finite():
        raise ValueError("Amount must be a finite number.")
    if amount <= 0:
        raise ValueError("Amount must be greater than zero.")
    return amount


def prompt_required(label: str) -> str:
    """Prompt until the user supplies non-whitespace text."""

    while True:
        value = input(f"{label}: ").strip()
        if value:
            return value
        print(f"{label} cannot be empty.")


def prompt_date(*, default: str | None = None, today_on_blank: bool = False) -> str:
    """Prompt for an ISO date, optionally using today or an existing value."""

    while True:
        if default:
            prompt = f"Date [YYYY-MM-DD] (current: {default}, Enter to keep): "
        elif today_on_blank:
            prompt = "Date [YYYY-MM-DD] (Enter for today): "
        else:
            prompt = "Date [YYYY-MM-DD]: "
        value = input(prompt).strip()
        if not value:
            if default:
                return default
            if today_on_blank:
                return datetime.now().date().isoformat()
        try:
            return _validated_date(value)
        except ValueError as exc:
            print(exc)


def prompt_amount(*, default: float | None = None) -> Decimal:
    """Prompt for a positive amount, optionally preserving an existing value."""

    while True:
        if default is None:
            prompt = f"Amount ({CURRENCY}): "
        else:
            prompt = (
                f"Amount ({CURRENCY}) (current: {float(default):,.2f}, "
                "Enter to keep): "
            )
        value = input(prompt).strip()
        if not value and default is not None:
            return Decimal(str(default))
        try:
            return _validated_amount(value)
        except ValueError as exc:
            print(exc)


def prompt_transaction_id() -> int:
    """Prompt for a positive transaction ID."""

    while True:
        value = input("Transaction ID: ").strip()
        try:
            transaction_id = int(value)
            if transaction_id <= 0:
                raise ValueError
            return transaction_id
        except ValueError:
            print("Transaction ID must be a positive whole number.")


class ExpenseTrackerCLI:
    """Coordinate user input, tracker operations, and report generation."""

    def __init__(self, tracker: ExpenseTracker) -> None:
        self.tracker = tracker
        self.reports = ReportGenerator(tracker)
        self._actions: dict[str, Callable[[], None]] = {
            "1": lambda: self.add_transaction("Income"),
            "2": lambda: self.add_transaction("Expense"),
            "3": self.view_all_transactions,
            "4": self.search_transactions,
            "5": self.update_transaction,
            "6": self.delete_transaction,
            "7": self.view_financial_summary,
            "8": self.view_monthly_summary,
            "9": self.view_category_summary,
            "10": self.export_csv,
            "11": self.export_excel,
            "12": self.generate_chart,
        }

    @staticmethod
    def print_banner() -> None:
        """Display the application heading."""

        print("\n" + "=" * 66)
        print("              SYNTEXCHUB EXPENSE TRACKER CLI")
        print("                     Currency: GHS")
        print("=" * 66)

    @staticmethod
    def print_menu() -> None:
        """Display all menu choices."""

        print("\nMAIN MENU")
        print("-" * 66)
        for number, option in enumerate(MENU_OPTIONS, start=1):
            print(f"{number:>2}. {option}")
        print("-" * 66)

    def run(self) -> None:
        """Run the interactive menu until the user exits."""

        self.print_banner()
        while True:
            self.print_menu()
            try:
                choice = input("Choose an option (1-13): ").strip()
                if choice == "13":
                    print("\nThank you for using Syntexchub Expense Tracker CLI. Goodbye!")
                    return
                action = self._actions.get(choice)
                if action is None:
                    print("Please enter a menu number from 1 to 13.")
                    continue
                action()
            except (EOFError, KeyboardInterrupt):
                print("\n\nSession ended safely. Goodbye!")
                return
            except ValidationError as exc:
                print(f"\nCould not complete the request: {exc}")
            except (OSError, RuntimeError) as exc:
                print(f"\nA file or report error occurred: {exc}")
            except Exception as exc:  # Keep the interactive session recoverable.
                print(f"\nAn unexpected error occurred: {exc}")

    def add_transaction(self, transaction_type: str) -> None:
        """Collect and save a new income or expense transaction."""

        print(f"\nADD {transaction_type.upper()}")
        print("-" * 40)
        transaction_date = prompt_date(today_on_blank=True)
        category = prompt_required("Category")
        description = prompt_required("Description")
        amount = prompt_amount()

        transaction_id = self.tracker.add_transaction(
            transaction_type=transaction_type,
            transaction_date=transaction_date,
            category=category,
            description=description,
            amount=amount,
        )
        print(
            f"\nSuccess: {transaction_type.lower()} #{transaction_id} saved "
            f"for {format_currency(amount)}."
        )

    def view_all_transactions(self) -> None:
        """Display every transaction."""

        print("\nALL TRANSACTIONS")
        display_transactions(self.tracker.get_all_transactions())

    def search_transactions(self) -> None:
        """Collect optional filters and show matching transactions."""

        print("\nSEARCH AND FILTER TRANSACTIONS")
        print("Leave any filter blank to ignore it.")

        while True:
            transaction_type = input("Type [income/expense]: ").strip()
            if not transaction_type or transaction_type.lower() in {"income", "expense"}:
                break
            print("Type must be income, expense, or blank.")

        category = input("Category: ").strip() or None

        while True:
            month = input("Month [YYYY-MM]: ").strip()
            if not month:
                month_value = None
                break
            try:
                month_value = _validated_month(month)
                break
            except ValueError as exc:
                print(exc)

        start_date = self._prompt_optional_date("Start date [YYYY-MM-DD]: ")
        end_date = self._prompt_optional_date("End date [YYYY-MM-DD]: ")
        if start_date and end_date and start_date > end_date:
            print("Start date cannot be later than end date.")
            return

        keyword = input("Description keyword: ").strip() or None
        results = self.tracker.filter_transactions(
            transaction_type=transaction_type or None,
            category=category,
            month=month_value,
            start_date=start_date,
            end_date=end_date,
            keyword=keyword,
        )
        display_transactions(results)

    @staticmethod
    def _prompt_optional_date(label: str) -> str | None:
        """Prompt for an optional ISO date."""

        while True:
            value = input(label).strip()
            if not value:
                return None
            try:
                return _validated_date(value)
            except ValueError as exc:
                print(exc)

    def update_transaction(self) -> None:
        """Update a transaction while preserving blank fields."""

        print("\nUPDATE TRANSACTION")
        transaction_id = prompt_transaction_id()
        current = self.tracker.get_transaction(transaction_id)
        if current is None:
            print(f"No transaction found with ID {transaction_id}.")
            return

        print("\nCurrent record:")
        display_transactions([current])
        print("\nPress Enter to preserve any current value.")

        transaction_date = prompt_date(default=str(current["transaction_date"]))

        while True:
            transaction_type = input(
                f"Type [Income/Expense] (current: {current['transaction_type']}): "
            ).strip()
            if not transaction_type:
                transaction_type = str(current["transaction_type"])
                break
            if transaction_type.lower() in {"income", "expense"}:
                break
            print("Type must be Income or Expense.")

        category = input(f"Category (current: {current['category']}): ").strip()
        description = input(f"Description (current: {current['description']}): ").strip()
        amount = prompt_amount(default=float(current["amount"]))

        updated = self.tracker.update_transaction(
            transaction_id,
            transaction_date=transaction_date,
            transaction_type=transaction_type,
            category=category or str(current["category"]),
            description=description or str(current["description"]),
            amount=amount,
        )
        if updated:
            print(f"\nSuccess: transaction #{transaction_id} was updated.")
        else:
            print(f"No transaction found with ID {transaction_id}.")

    def delete_transaction(self) -> None:
        """Delete a transaction only after explicit confirmation."""

        print("\nDELETE TRANSACTION")
        transaction_id = prompt_transaction_id()
        transaction = self.tracker.get_transaction(transaction_id)
        if transaction is None:
            print(f"No transaction found with ID {transaction_id}.")
            return

        print("\nRecord selected for deletion:")
        display_transactions([transaction])
        confirmation = input("Delete this transaction? [y/N]: ").strip().lower()
        if confirmation != "y":
            print("Deletion cancelled. No records were changed.")
            return

        if self.tracker.delete_transaction(transaction_id):
            print(f"Success: transaction #{transaction_id} was deleted.")
        else:
            print(f"No transaction found with ID {transaction_id}.")

    def view_financial_summary(self) -> None:
        """Display overall totals and transaction counts."""

        summary = self.tracker.get_financial_summary()
        print("\nFINANCIAL SUMMARY")
        print("-" * 48)
        print(f"{'Total Income':<30}{format_currency(summary['total_income']):>18}")
        print(f"{'Total Expenses':<30}{format_currency(summary['total_expenses']):>18}")
        print(f"{'Current Balance':<30}{format_currency(summary['balance']):>18}")
        print("-" * 48)
        print(f"{'Income Transactions':<35}{summary['income_count']:>13}")
        print(f"{'Expense Transactions':<35}{summary['expense_count']:>13}")
        print(f"{'Total Transactions':<35}{summary['transaction_count']:>13}")

    def view_monthly_summary(self) -> None:
        """Prompt for a year/month and display its totals."""

        print("\nMONTHLY SUMMARY")
        while True:
            year_text = input("Year [YYYY]: ").strip()
            month_text = input("Month [1-12]: ").strip()
            try:
                year = int(year_text)
                month = int(month_text)
                if not 1 <= year <= 9999 or not 1 <= month <= 12:
                    raise ValueError
                break
            except ValueError:
                print("Enter a valid year and a month from 1 to 12.")

        summary = self.tracker.get_monthly_summary(year, month)
        print(f"\nSUMMARY FOR {year:04d}-{month:02d}")
        print("-" * 48)
        print(f"{'Income':<30}{format_currency(summary['total_income']):>18}")
        print(f"{'Expenses':<30}{format_currency(summary['total_expenses']):>18}")
        print(f"{'Balance':<30}{format_currency(summary['balance']):>18}")
        print(f"{'Transaction Count':<35}{summary['transaction_count']:>13}")

    def view_category_summary(self) -> None:
        """Display expense totals and percentages by category."""

        categories = self.tracker.get_category_summary()
        print("\nEXPENSES BY CATEGORY")
        if not categories:
            print("No expense transactions found.")
            return

        print("-" * 64)
        print(f"{'Category':<30}{'Total':>20}{'Percentage':>14}")
        print("-" * 64)
        for row in categories:
            print(
                f"{_shorten(row['category'], 30):<30}"
                f"{format_currency(row['total']):>20}"
                f"{float(row['percentage']):>13.2f}%"
            )
        print("-" * 64)

    def export_csv(self) -> None:
        """Export all transactions to a timestamped CSV file."""

        path = self.reports.export_to_csv()
        print(f"\nCSV export created successfully: {path.resolve()}")

    def export_excel(self) -> None:
        """Export transactions and summary to a styled Excel workbook."""

        path = self.reports.export_to_excel()
        print(f"\nExcel export created successfully: {path.resolve()}")

    def generate_chart(self) -> None:
        """Generate a category expense bar chart when expense data exists."""

        path = self.reports.generate_expense_chart()
        if path is None:
            print("\nNo expenses found. Add an expense before generating a chart.")
            return
        print(f"\nExpense chart created successfully: {path.resolve()}")


def build_parser() -> argparse.ArgumentParser:
    """Create the command-line argument parser."""

    parser = argparse.ArgumentParser(
        description="Record and report income and expenses from the command line."
    )
    parser.add_argument(
        "--database",
        default="expense_tracker.db",
        help="SQLite database path (default: expense_tracker.db)",
    )
    parser.add_argument(
        "--seed",
        action="store_true",
        help="Add optional fictional sample transactions to an empty database and exit",
    )
    return parser


def main() -> None:
    """Application entry point."""

    arguments = build_parser().parse_args()
    tracker = ExpenseTracker(Path(arguments.database))

    if arguments.seed:
        added = tracker.seed_sample_data()
        if added:
            print(f"Added {added} fictional sample transactions.")
        else:
            print("Seed skipped: the selected database already contains transactions.")
        return

    ExpenseTrackerCLI(tracker).run()


if __name__ == "__main__":
    main()

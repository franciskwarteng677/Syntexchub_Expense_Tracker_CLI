"""Export and chart-generation services for the expense tracker.

The optional third-party packages are imported only by the features that need
them.  This keeps CSV exports available even when Excel or chart dependencies
have not yet been installed.
"""

from __future__ import annotations

import csv
import os
from datetime import date, datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

from tracker import ExpenseTracker


TRANSACTION_FIELDS = (
    "id",
    "transaction_date",
    "transaction_type",
    "category",
    "description",
    "amount",
    "created_at",
)


class ReportGenerator:
    """Create reports from transactions managed by an :class:`ExpenseTracker`."""

    def __init__(self, tracker: ExpenseTracker) -> None:
        """Store the tracker used as the source for all generated reports."""

        self.tracker = tracker

    @staticmethod
    def _output_path(output_dir: str | Path, stem: str, suffix: str) -> Path:
        """Create *output_dir* and return a collision-resistant report path."""

        directory = Path(output_dir)
        try:
            directory.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise RuntimeError(
                f"Could not create the report folder '{directory}': {exc}"
            ) from exc

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        candidate = directory / f"{stem}_{timestamp}{suffix}"
        counter = 1
        while candidate.exists():
            candidate = directory / f"{stem}_{timestamp}_{counter}{suffix}"
            counter += 1
        return candidate

    @staticmethod
    def _value(record: Any, field: str, position: int) -> Any:
        """Read a field from a mapping, sqlite row, object, or tuple record."""

        if isinstance(record, Mapping):
            return record.get(field)
        try:
            return record[field]
        except (KeyError, TypeError, IndexError):
            pass
        if hasattr(record, field):
            return getattr(record, field)
        if isinstance(record, Sequence) and not isinstance(record, (str, bytes)):
            try:
                return record[position]
            except IndexError:
                return None
        return None

    @classmethod
    def _transaction_values(cls, record: Any) -> list[Any]:
        """Return transaction values in the project's canonical column order."""

        return [
            cls._value(record, field, position)
            for position, field in enumerate(TRANSACTION_FIELDS)
        ]

    @staticmethod
    def _summary_value(
        summary: Mapping[str, Any], key: str, *aliases: str
    ) -> Any:
        """Read a canonical financial-summary value with legacy aliases."""

        for name in (key, *aliases):
            if name in summary:
                return summary[name]
        return 0

    def export_to_csv(self, output_dir: str | Path = "exports") -> Path:
        """Export every transaction to a timestamped UTF-8 CSV file.

        The file always contains the full database header, including when no
        transactions exist.
        """

        destination = self._output_path(
            output_dir, "transactions", ".csv"
        )
        try:
            transactions = self.tracker.get_all_transactions()
            with destination.open("x", encoding="utf-8", newline="") as csv_file:
                writer = csv.writer(csv_file)
                writer.writerow(TRANSACTION_FIELDS)
                for transaction in transactions:
                    writer.writerow(self._transaction_values(transaction))
        except (OSError, csv.Error) as exc:
            raise RuntimeError(
                f"Could not export transactions to CSV '{destination}': {exc}"
            ) from exc
        return destination

    def export_to_excel(self, output_dir: str | Path = "exports") -> Path:
        """Export transactions and a financial summary to a styled workbook."""

        try:
            from openpyxl import Workbook
            from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
        except ImportError as exc:
            raise RuntimeError(
                "Excel export requires openpyxl. Install it with "
                "'python -m pip install openpyxl'."
            ) from exc

        destination = self._output_path(
            output_dir, "transactions", ".xlsx"
        )
        try:
            transactions = self.tracker.get_all_transactions()
            summary = self.tracker.get_financial_summary()

            workbook = Workbook()
            worksheet = workbook.active
            worksheet.title = "Transactions"

            header_fill = PatternFill("solid", fgColor="1F4E78")
            header_font = Font(color="FFFFFF", bold=True)
            accent_fill = PatternFill("solid", fgColor="D9EAF7")
            light_fill = PatternFill("solid", fgColor="F4F8FB")
            thin_gray = Side(style="thin", color="D9E1F2")
            cell_border = Border(bottom=thin_gray)
            currency_format = '"GHS" #,##0.00;[Red]-"GHS" #,##0.00'

            display_headers = (
                "ID",
                "Transaction Date",
                "Transaction Type",
                "Category",
                "Description",
                "Amount (GHS)",
                "Created At",
            )
            worksheet.append(display_headers)
            for cell in worksheet[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
            worksheet.row_dimensions[1].height = 24

            for row_number, transaction in enumerate(transactions, start=2):
                values = self._transaction_values(transaction)
                values[1] = self._excel_date(values[1], include_time=False)
                values[5] = self._number(values[5])
                values[6] = self._excel_date(values[6], include_time=True)
                worksheet.append(values)

                if row_number % 2 == 0:
                    for cell in worksheet[row_number]:
                        cell.fill = light_fill
                for cell in worksheet[row_number]:
                    cell.border = cell_border
                    cell.alignment = Alignment(vertical="top")
                worksheet.cell(row=row_number, column=2).number_format = "yyyy-mm-dd"
                worksheet.cell(row=row_number, column=6).number_format = currency_format
                worksheet.cell(row=row_number, column=6).alignment = Alignment(
                    horizontal="right", vertical="top"
                )
                worksheet.cell(row=row_number, column=7).number_format = (
                    "yyyy-mm-dd hh:mm:ss"
                )

            worksheet.freeze_panes = "A2"
            worksheet.auto_filter.ref = f"A1:G{max(1, worksheet.max_row)}"
            worksheet.column_dimensions["A"].width = 10
            worksheet.column_dimensions["B"].width = 18
            worksheet.column_dimensions["C"].width = 20
            worksheet.column_dimensions["D"].width = 24
            worksheet.column_dimensions["E"].width = 44
            worksheet.column_dimensions["F"].width = 18
            worksheet.column_dimensions["G"].width = 22

            summary_sheet = workbook.create_sheet("Financial Summary")
            summary_sheet.merge_cells("A1:B1")
            summary_sheet["A1"] = "Financial Summary"
            summary_sheet["A1"].fill = header_fill
            summary_sheet["A1"].font = Font(color="FFFFFF", bold=True, size=14)
            summary_sheet["A1"].alignment = Alignment(horizontal="center")
            summary_sheet.row_dimensions[1].height = 28

            summary_rows = (
                (
                    "Total Income",
                    self._summary_value(summary, "total_income"),
                    True,
                ),
                (
                    "Total Expenses",
                    self._summary_value(summary, "total_expenses"),
                    True,
                ),
                (
                    "Current Balance",
                    self._summary_value(summary, "balance", "current_balance"),
                    True,
                ),
                (
                    "Income Transactions",
                    self._summary_value(summary, "income_count"),
                    False,
                ),
                (
                    "Expense Transactions",
                    self._summary_value(summary, "expense_count"),
                    False,
                ),
                (
                    "Total Transactions",
                    self._summary_value(
                        summary, "transaction_count", "total_transactions"
                    ),
                    False,
                ),
            )
            summary_sheet.append(())
            summary_sheet.append(("Metric", "Value"))
            for cell in summary_sheet[3]:
                cell.fill = accent_fill
                cell.font = Font(bold=True, color="1F1F1F")
                cell.alignment = Alignment(horizontal="center")

            for row_number, (label, value, is_currency) in enumerate(
                summary_rows, start=4
            ):
                summary_sheet.append((label, self._number(value)))
                summary_sheet.cell(row=row_number, column=1).font = Font(bold=True)
                summary_sheet.cell(row=row_number, column=1).fill = (
                    light_fill if row_number % 2 == 0 else PatternFill()
                )
                summary_sheet.cell(row=row_number, column=2).fill = (
                    light_fill if row_number % 2 == 0 else PatternFill()
                )
                if is_currency:
                    summary_sheet.cell(row=row_number, column=2).number_format = (
                        currency_format
                    )
                else:
                    summary_sheet.cell(row=row_number, column=2).number_format = "0"

            summary_sheet.freeze_panes = "A4"
            summary_sheet.column_dimensions["A"].width = 28
            summary_sheet.column_dimensions["B"].width = 22
            summary_sheet.sheet_view.showGridLines = False
            worksheet.sheet_view.showGridLines = False

            workbook.save(destination)
        except (OSError, ValueError, TypeError) as exc:
            raise RuntimeError(
                f"Could not export transactions to Excel '{destination}': {exc}"
            ) from exc
        return destination

    def generate_expense_chart(
        self, output_dir: str | Path = "charts"
    ) -> Path | None:
        """Save an expense-by-category bar chart, or return ``None`` if empty."""

        try:
            category_summary = self.tracker.get_category_summary()
            categories: list[str] = []
            totals: list[float] = []
            for position, item in enumerate(category_summary):
                category = self._value(item, "category", 0)
                total = self._value(item, "total", 1)
                if total is None:
                    total = self._value(item, "amount", 1)
                numeric_total = self._number(total)
                if numeric_total > 0:
                    categories.append(str(category or "Uncategorized"))
                    totals.append(numeric_total)

            if not totals:
                return None

            destination = self._output_path(
                output_dir, "expenses_by_category", ".png"
            )
            cache_directory = Path(output_dir) / ".matplotlib-cache"
            try:
                cache_directory.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                raise RuntimeError(
                    f"Could not create the chart cache folder "
                    f"'{cache_directory}': {exc}"
                ) from exc
            os.environ.setdefault("MPLCONFIGDIR", str(cache_directory.resolve()))

            try:
                import matplotlib

                matplotlib.use("Agg")
                import matplotlib.pyplot as plt
            except ImportError as exc:
                raise RuntimeError(
                    "Chart generation requires matplotlib. Install it with "
                    "'python -m pip install matplotlib'."
                ) from exc
            figure_width = max(8.0, min(16.0, len(categories) * 1.25))
            figure, axis = plt.subplots(figsize=(figure_width, 6))
            bars = axis.bar(categories, totals, color="#2F75B5", edgecolor="#1F4E78")
            axis.set_title("Expenses by Category", fontsize=16, fontweight="bold")
            axis.set_xlabel("Category")
            axis.set_ylabel("Amount (GHS)")
            axis.grid(axis="y", linestyle="--", alpha=0.35)
            axis.set_axisbelow(True)
            axis.tick_params(axis="x", rotation=30)
            axis.bar_label(
                bars,
                labels=[f"GHS {total:,.2f}" for total in totals],
                padding=3,
                fontsize=9,
            )
            figure.tight_layout()
            figure.savefig(destination, dpi=180, bbox_inches="tight")
            plt.close(figure)
        except (OSError, ValueError, TypeError) as exc:
            raise RuntimeError(f"Could not generate the expense chart: {exc}") from exc
        return destination

    @staticmethod
    def _number(value: Any) -> float:
        """Convert database numeric values to numbers suitable for reports."""

        if value in (None, ""):
            return 0.0
        return float(value)

    @staticmethod
    def _excel_date(value: Any, *, include_time: bool) -> Any:
        """Convert ISO date text to native Excel dates when possible."""

        if isinstance(value, (datetime, date)):
            return value
        if not isinstance(value, str) or not value.strip():
            return value

        text = value.strip()
        try:
            if include_time:
                return datetime.fromisoformat(text.replace("Z", "+00:00")).replace(
                    tzinfo=None
                )
            return date.fromisoformat(text[:10])
        except ValueError:
            return text

# Syntexchub Expense Tracker CLI

A professional, beginner-friendly command-line application for recording income and expenses, reviewing financial activity, and exporting useful reports. Transactions are stored locally in SQLite, so they remain available after the program closes.

## Internship information

- **Programme:** Syntexchub Python Programming Internship
- **Task:** Week 4 — Expense Tracker CLI
- **Author:** Francis Kwarteng

All people, descriptions, categories, and monetary values used in this README or by the optional seed feature are fictional and are provided only for demonstration and testing.

## Features

- Add income and expense transactions in Ghana cedis (GHS).
- Use today's date automatically or enter a date in `YYYY-MM-DD` format.
- Store transactions permanently in a database created on first use.
- View transactions in a readable console table.
- Filter by transaction type, category, month, date range, or description keyword.
- Update and delete records safely by transaction ID.
- Review overall, monthly, and expense-by-category summaries.
- Export all transactions to timestamped CSV and formatted Excel files.
- Generate a PNG bar chart of spending by category.
- Validate user input and show helpful error messages without crashing the menu.
- Optionally load a small fictional demonstration dataset.
- Run automated tests against an isolated temporary database.

## Technologies used

- Python 3
- SQLite and Python's built-in `sqlite3` module
- `openpyxl` for Excel workbooks
- `matplotlib` for expense charts
- `unittest` for automated testing

## Project structure

```text
Syntexchub_Expense_Tracker_CLI/
|-- main.py                         # Interactive menu and application entry point
|-- database.py                     # SQLite connection and schema management
|-- tracker.py                      # Transaction operations, validation, and summaries
|-- reports.py                      # CSV, Excel, and chart generation
|-- requirements.txt                # Third-party dependencies
|-- README.md                       # Project documentation
|-- .gitignore                      # Files intentionally excluded from Git
`-- tests/
    |-- __init__.py
    `-- test_expense_tracker.py      # Isolated unittest test suite
```

The application creates these runtime items when needed:

```text
expense_tracker.db                  # Local application database
exports/                            # Timestamped CSV and Excel reports
charts/                             # Timestamped PNG charts
```

These generated files and folders are ignored by Git.

## Installation

1. Install Python 3 and confirm that the Windows Python Launcher can find it:

   ```bash
   py -3 --version
   ```

   The commands below use `py -3`, which was verified on Windows for this
   project. On macOS or Linux, replace `py -3` with `python3`. If an activated
   virtual environment already maps `python` to Python 3, `python` also works.

2. Open a terminal in the project directory.

3. Create a virtual environment:

   ```bash
   py -3 -m venv .venv
   ```

4. Activate it on Windows PowerShell:

   ```powershell
   .venv\Scripts\Activate.ps1
   ```

   On macOS or Linux, use:

   ```bash
   source .venv/bin/activate
   ```

5. Install the required packages:

   ```bash
   py -3 -m pip install -r requirements.txt
   ```

The only third-party dependencies are `openpyxl` and `matplotlib`. SQLite and `unittest` are included with Python.

## Run the application

From the project directory on Windows, run exactly:

```bash
py -3 main.py
```

The database and its table are created automatically the first time the application starts.

## Menu guide

| No. | Menu option | What it does |
|---:|---|---|
| 1 | Add Income | Records money received after asking for date, category, description, and amount. |
| 2 | Add Expense | Records money spent after asking for date, category, description, and amount. |
| 3 | View All Transactions | Shows every saved transaction with its ID, date, type, category, description, and GHS amount. |
| 4 | Search and Filter Transactions | Finds records by type, category, month, start/end date, or a keyword in the description. Blank filters are ignored. |
| 5 | Update Transaction | Looks up an ID, displays the current record, and lets you change selected fields. Leave a prompt blank to keep its current value. |
| 6 | Delete Transaction | Displays the selected record and deletes it only after a `y` confirmation. |
| 7 | View Financial Summary | Displays total income, total expenses, current balance, income count, expense count, and overall transaction count. |
| 8 | View Monthly Summary | Displays income, expenses, balance, and transaction count for a selected year and month. |
| 9 | View Category Summary | Groups expenses by category and displays each total and its percentage of all expenses. |
| 10 | Export Transactions to CSV | Writes all transaction fields to a timestamped `.csv` file in `exports/`. |
| 11 | Export Transactions to Excel | Creates a formatted `.xlsx` report with transaction and financial-summary worksheets in `exports/`. |
| 12 | Generate Expense Chart | Saves a PNG bar chart of expense totals by category in `charts/`. |
| 13 | Exit | Closes the application cleanly. |

## Example usage

The following example is fictional:

```text
Select an option: 1
Date (YYYY-MM-DD, press Enter for today): 2026-07-01
Category: Internship Stipend
Description: Fictional July stipend
Amount (GHS): 1800.00
Income added successfully.

Select an option: 2
Date (YYYY-MM-DD, press Enter for today): 2026-07-02
Category: Transport
Description: Fictional bus fare
Amount (GHS): 25.50
Expense added successfully.
```

Choose option **3** to see both entries, or option **7** to see a balance of `GHS 1,774.50` for this example.

## Database

`expense_tracker.db` is created automatically in the project directory when the application first runs. The application creates a `transactions` table with the following fields:

| Field | Purpose |
|---|---|
| `id` | Unique integer transaction ID. |
| `transaction_date` | Transaction date stored as `YYYY-MM-DD`. |
| `transaction_type` | Either `Income` or `Expense`. |
| `category` | User-provided financial category. |
| `description` | Short explanation of the transaction. |
| `amount` | Positive transaction amount. |
| `created_at` | Timestamp showing when the record was created. |

SQLite keeps the records between program runs and requires no separate database server. Tests explicitly supply a uniquely named temporary database path, so they never use or modify the real `expense_tracker.db` file.

## Searching and filtering

Choose option **4** and enter any filters you need. Type and category matching is case-insensitive, and category or description keyword searches can match part of the stored text. Enter a month as `YYYY-MM`; enter range boundaries as `YYYY-MM-DD`. You may leave fields blank to skip them. When both a start and end date are supplied, both boundary dates are included.

## CSV export

1. Choose option **10**.
2. The application creates `exports/` if it does not exist.
3. A timestamped CSV file is saved there with every transaction field, including the ID and creation timestamp.

CSV reports can be opened in spreadsheet applications or any text editor. If there are no transactions, the exported file still contains the correct header row and no data rows.

## Excel export

1. Install dependencies with `py -3 -m pip install -r requirements.txt`.
2. Choose option **11**.
3. Open the timestamped `.xlsx` file created in `exports/`.

The transaction worksheet includes a bold styled header, a frozen top row, filters, adjusted column widths, and currency-formatted amounts. A second worksheet contains total income, total expenses, balance, and transaction counts.

## Expense chart

Choose option **12** to create a timestamped PNG bar chart in `charts/`. Each bar represents the total expenses for one category. `matplotlib` is required and is installed through `requirements.txt`. If no expenses exist, the program explains that a chart cannot yet be generated.

## Optional fictional sample data

Sample records are never inserted automatically. To add the clearly fictional demonstration records to the default database, run:

```bash
py -3 main.py --seed
```

The seed command inserts records only when the selected database contains no transactions; it leaves a non-empty database unchanged. For a completely separate demonstration database, provide an explicit path:

```bash
py -3 main.py --seed --database demo_expense_tracker.db
```

Use seeded data only for demonstrations. Your own financial information is never bundled with the project.

## Input validation and error handling

The application rejects:

- dates that are not real calendar dates in `YYYY-MM-DD` format;
- empty categories or descriptions;
- zero, negative, non-numeric, `NaN`, or infinite amounts;
- unsupported transaction types;
- invalid year, month, date-range, menu-choice, and transaction-ID input.

Update values receive the same validation as new transactions. A blank update prompt preserves the existing value. Before deletion, the current record is displayed and a `y/n` confirmation is required. Missing IDs, empty query results, absent expenses, database errors, and report-generation problems produce readable messages, while the interactive menu remains available whenever recovery is safe.

## Run the tests

The test suite uses Python's built-in `unittest` framework and a fresh, uniquely named temporary database file for every test. It covers income and expense creation, financial totals and counts, updates, deletion, every supported filter, and invalid amounts. It does not alter the real application database.

From the project directory on Windows, run exactly:

```bash
py -3 -m unittest discover -s tests -v
```

You can also check every Python file for syntax errors with:

```bash
py -3 -m compileall .
```

## Quick command reference

```bash
# Install dependencies
py -3 -m pip install -r requirements.txt

# Start the application
py -3 main.py

# Optionally seed an empty database with fictional records
py -3 main.py --seed

# Run all automated tests
py -3 -m unittest discover -s tests -v
```

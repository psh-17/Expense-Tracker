<<<<<<< HEAD
# Personal & Family Expense Tracker

A modern, offline-first Windows desktop financial management application built with **Python**, **PySide6 (Qt)**, **SQLite**, **Matplotlib**, **OpenPyXL**, and **ReportLab**.

---

## 🌟 Key Features

### 1. Dynamic Running Balance Engine
- **Accurate Mathematical Ledger**: Prevents stale calculation bugs by deriving Previous Balance and Net Balance dynamically from chronologically ordered transactions (`transaction_date ASC, created_at ASC, transaction_id ASC`).
- **Formulas**:
  - First Transaction: $\text{Previous Balance} = \text{Initial Balance}$
  - Subsequent Transactions: $\text{Previous Balance} = \text{Previous Transaction Net Balance}$
  - **Credit**: $\text{Net Balance} = \text{Previous Balance} + \text{Amount}$
  - **Debit**: $\text{Net Balance} = \text{Previous Balance} - \text{Amount}$
- **Automatic Recalculation**: Any change (adding, updating, deleting a transaction, or modifying the initial balance) instantly ripples through and updates all downstream balances.

### 2. Modern Financial Dashboard
- **6 Key Financial KPI Cards**:
  1. **Initial Balance** (Configurable starting capital, default: ₹10,580.00)
  2. **Total Credits** (Total recorded income highlighted in emerald green)
  3. **Total Debits** (Total recorded expenses highlighted in crimson red)
  4. **Current Net Balance** (Prominently displayed running standing)
  5. **Total Personal Expenses** (Debits categorized under Personal)
  6. **Total Family Expenses** (Debits categorized under Family)
- **Quick Action Bar**: One-click shortcuts for adding transactions, viewing the ledger, and opening analytics.
- **Recent Transactions Ledger**: Displays latest activity with conditional color coding and running balances.

### 3. Comprehensive Transaction History & Ledger
- **9-Column Table View**:
  1. `S.No` (Chronological sequence number)
  2. `Date` (Formatted as `DD Mon YYYY`)
  3. `Amount` (Conditional green for credits, red for debits with ₹ currency)
  4. `Credit / Debit` (Distinct status badge)
  5. `Purpose` (Description text)
  6. `Personal / Family` (Category tag)
  7. `Previous Balance`
  8. `Net Balance` (Green if positive, red if negative)
  9. `Actions` (In-place **Edit** and **Delete** buttons)
- **Advanced Filters & Sorting**:
  - Real-time search by purpose or keyword.
  - Credit/Debit type filter.
  - Personal/Family category filter.
  - Optional Date-range filter (From Date to To Date).
  - Sort by date (Newest First or Oldest First).
  - Configurable pagination (25, 50, 100, All).
- **Safety First**: Confirmation prompt before deleting any transaction.

### 4. Interactive Financial Analytics (Matplotlib)
- **Monthly Income vs Expenses**: Grouped bar charts comparing monthly earnings and expenditures.
- **Personal vs Family Expenses**: Donut chart visualizing expenditure share with exact percentages and ₹ values.
- **Current Balance Trend**: Trajectory line graph mapping running balance growth over time.
- **Monthly Expense Trends & Credit Trends**: Area line charts highlighting spending patterns.
- **Date-Range Filtering**: Analyze custom financial periods with real-time summary statistics.

### 5. Multi-Format Export & Safe Backup
- **Excel Export (.xlsx)**:
  - Generates full ledger with **dynamic Excel formulas** for running balances:
    - `=IF(D8="Credit", G8+C8, G8-C8)`
  - Preserves conditional formatting (green fills for credits, red fills for debits, color highlights for net balance).
  - Top summary KPI cards and double-bottom border total row.
- **PDF Report (.pdf)**:
  - High-resolution Landscape A4 ReportLab layout.
  - Application branding, generated timestamp, summary metric cards, zebra-striped ledger table, and dynamic "Page X of Y" canvas numbering.
- **CSV Export (.csv)**:
  - Clean UTF-8 CSV with BOM for universal spreadsheet compatibility.
- **Database Backup & Restore**:
  - Online SQLite backup API (`sqlite3.backup()`).
  - Safe restoration with pre-restore backup safeguards and schema validation.

### 6. Desktop UI & Design Aesthetics
- **Theme Support**: Seamless toggle between clean Light Theme and modern Dark Mode.
- **Indian Rupee Formatting**: Native Indian numbering system formatting (`₹10,580.00`, `₹1,00,000.00`).
- **Global Keyboard Shortcuts**:
  - `Ctrl + D`: Navigate to Dashboard
  - `Ctrl + T`: Navigate to Transactions Ledger
  - `Ctrl + N`: Open Add Transaction form
  - `Ctrl + A`: Open Analytics
  - `Ctrl + ,`: Open Settings
  - `F5`: Refresh data across all views
- **Persistent Storage**: SQLite database stored in `%APPDATA%\ExpenseTracker\PersonalExpenseTracker\expense_tracker.db`, ensuring user data is never lost across app updates or reboots.

---

## 🛠️ Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python 3 |
| GUI Framework | PySide6 (Qt 6.12) |
| Database Engine | SQLite 3 (WAL mode) |
| Data Visualization | Matplotlib (`FigureCanvasQTAgg`) |
| Excel Generation | OpenPyXL |
| PDF Reporting | ReportLab |
| Executable Bundler | PyInstaller |

---

## 🚀 Running from Source

```bash
# 1. Install dependencies
pip install PySide6 openpyxl reportlab matplotlib pyinstaller

# 2. Run application
python main.py

# 3. Run automated test suite
python -m unittest discover tests
```

---

## 📦 Building Standalone Executable (.exe)

```bash
python build_exe.py
```
The standalone executable will be generated at:
`dist\PersonalExpenseTracker\PersonalExpenseTracker.exe`

=======
# Expense-Tracker
Personal &amp; Family Expense Tracker for Windows: dynamic running-balance ledger, Account &amp; Cash Wallet tracking, Excel/CSV bank statement import, charts, backups, and standalone .exe packaging.
>>>>>>> 096220a65740fb0506534f184ed00a9465052569

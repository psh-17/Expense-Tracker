"""
Tests for bank statement parser and import engine.
"""

import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import openpyxl

from expense_tracker.models.database import DatabaseManager
from expense_tracker.models.transaction import Transaction
from expense_tracker.services.bank_import_service import BankImportService, parse_date_string, guess_category_and_type
from expense_tracker.services.ledger_service import LedgerService


class TestBankImport(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_import.db"
        self.db = DatabaseManager(self.db_path)
        self.importer = BankImportService(self.db)
        self.service = LedgerService(self.db)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_date_parser(self):
        self.assertEqual(parse_date_string("01.11.2026"), "2026-11-01")
        self.assertEqual(parse_date_string("01-11-2026"), "2026-11-01")
        self.assertEqual(parse_date_string("2026-11-01"), "2026-11-01")
        self.assertEqual(parse_date_string("01/11/2026"), "2026-11-01")

    def test_guess_category_food_and_groceries(self):
        pay1, cat1, tag1, t1 = guess_category_and_type("Zomato Ltd Payment")
        self.assertEqual(pay1, "Personal")
        self.assertEqual(cat1, "Food")
        self.assertIn("Food", tag1)

        pay2, cat2, tag2, t2 = guess_category_and_type("Zepto Quick Commerce")
        self.assertEqual(pay2, "Family")
        self.assertEqual(cat2, "Groceries")
        self.assertIn("Groceries", tag2)

        pay3, cat3, tag3, t3 = guess_category_and_type("PVR Movie Tickets")
        self.assertEqual(pay3, "Personal")
        self.assertEqual(cat3, "Entertainment")

        pay4, cat4, tag4, t4 = guess_category_and_type("ATM Withdrawal Bank")
        self.assertEqual(pay4, "Personal")
        self.assertEqual(cat4, "Banking")

    def test_csv_bank_import_and_deduplication(self):
        csv_file = Path(self.temp_dir.name) / "test_statement.csv"
        csv_content = """Date,Narration,Withdrawal,Deposit
01-11-2026,DEEPTHI VA,,220.00
01-11-2026,Melting ca Food,420.00,
02-11-2026,GARUDA FIL Petrol,100.00,
"""
        csv_file.write_text(csv_content, encoding="utf-8")

        parsed = self.importer.parse_file(csv_file)
        self.assertEqual(len(parsed), 3)

        # First import
        imported, skipped = self.importer.import_transactions(parsed, skip_duplicates=True)
        self.assertEqual(imported, 3)
        self.assertEqual(skipped, 0)

        # Duplicate import attempt
        imported2, skipped2 = self.importer.import_transactions(parsed, skip_duplicates=True)
        self.assertEqual(imported2, 0)
        self.assertEqual(skipped2, 3)

        # Ledger check
        ledger, current_bal = self.service.calculate_ledger()
        self.assertEqual(len(ledger), 3)

    def test_import_sets_initial_balance_from_balance_column(self):
        csv_file = Path(self.temp_dir.name) / "with_balance.csv"
        # Reverse-chronological bank export (newest at top, oldest at bottom)
        csv_content = """Date,Narration,Withdrawal,Deposit,Balance
02-11-2026,Zomato Food,420.00,,10380.42
01-11-2026,DEEPTHI VA,,220.00,10800.42
"""
        csv_file.write_text(csv_content, encoding="utf-8")

        parsed = self.importer.parse_file(csv_file)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0].transaction_date, "2026-11-01")
        self.assertEqual(parsed[0].previous_balance, 10580.42)

        imported, skipped = self.importer.import_transactions(parsed, skip_duplicates=True)
        self.assertEqual(imported, 2)
        self.assertEqual(skipped, 0)
        self.assertEqual(self.service.get_settings().initial_balance, 10580.42)

        ledger, current_bal = self.service.calculate_ledger()
        self.assertEqual(ledger[0].previous_balance, 10580.42)
        self.assertEqual(ledger[0].net_balance, 10800.42)
        self.assertEqual(ledger[1].net_balance, 10380.42)
        self.assertEqual(current_bal, 10380.42)

    def test_import_updates_initial_balance_from_first_statement_transaction(self):
        csv_file = Path(self.temp_dir.name) / "with_prev_balance.csv"
        csv_content = """Date,Amount,Type,Purpose,Type of Payment,Category,Previous Balance
2026-11-01,500.00,Debit,Groceries,Family,Groceries,25000.00
"""
        csv_file.write_text(csv_content, encoding="utf-8")

        parsed = self.importer.parse_file(csv_file)
        self.assertEqual(parsed[0].previous_balance, 25000.0)
        self.importer.import_transactions(parsed)
        self.assertEqual(self.service.get_settings().initial_balance, 25000.0)

        # Importing a bank statement on top of existing transactions also adopts its 1st tx previous balance
        csv_file2 = Path(self.temp_dir.name) / "second.csv"
        csv_file2.write_text(
            "Date,Amount,Type,Purpose,Previous Balance\n2026-11-02,100.00,Debit,Coffee,999.00\n",
            encoding="utf-8",
        )
        parsed2 = self.importer.parse_file(csv_file2)
        self.importer.import_transactions(parsed2)
        self.assertEqual(self.service.get_settings().initial_balance, 999.0)

        # Opting out preserves current initial_balance
        csv_file3 = Path(self.temp_dir.name) / "third.csv"
        csv_file3.write_text(
            "Date,Amount,Type,Purpose,Previous Balance\n2026-11-03,50.00,Debit,Tea,777.00\n",
            encoding="utf-8",
        )
        parsed3 = self.importer.parse_file(csv_file3)
        self.importer.import_transactions(parsed3, update_initial_balance=False)
        self.assertEqual(self.service.get_settings().initial_balance, 999.0)

    def test_same_day_reverse_statement_and_negative_withdrawal_balance(self):
        csv_file = Path(self.temp_dir.name) / "same_day_reverse.csv"
        # Bank header banner + same-day reverse chronological rows (afternoon row listed first)
        csv_content = (
            "Bank Statement Summary\n"
            "Account: XXXX1234\n"
            "Tran Date,Particulars,Withdrawal Amt,Deposit Amt,Closing Bal\n"
            "01-11-2026,Evening Coffee,-150.00,,14850.00\n"
            "01-11-2026,Morning Salary,,5000.00,15000.00\n"
        )
        csv_file.write_text(csv_content, encoding="utf-8")

        parsed = self.importer.parse_file(csv_file)
        self.assertEqual(len(parsed), 2)
        # Reordered to chronological: Morning Salary first (prev_bal=10000), then Evening Coffee (prev_bal=15000)
        self.assertEqual(parsed[0].transaction_type, "Credit")
        self.assertEqual(parsed[0].amount, 5000.0)
        self.assertEqual(parsed[0].previous_balance, 10000.0)
        self.assertEqual(parsed[1].transaction_type, "Debit")
        self.assertEqual(parsed[1].amount, 150.0)

        self.importer.import_transactions(parsed)
        self.assertEqual(self.service.get_settings().initial_balance, 10000.0)
        _, current_bal = self.service.calculate_ledger()
        self.assertEqual(current_bal, 14850.0)

    def test_excel_import_when_active_sheet_is_none(self):
        """Regression test for workbooks where openpyxl wb.active is None."""
        xlsx_file = Path(self.temp_dir.name) / "no_active.xlsx"
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Statement"
        ws.append(["Date", "Narration", "Withdrawal", "Deposit", "Balance"])
        ws.append(["2026-11-01", "Salary Credit", None, 5000.0, 15000.0])
        ws.append(["2026-11-02", "Swiggy Food", 350.0, None, 14650.0])
        wb.save(str(xlsx_file))
        wb.close()

        real_load = openpyxl.load_workbook

        def load_with_none_active(*args, **kwargs):
            loaded = real_load(*args, **kwargs)
            loaded._active_sheet_index = 99  # Makes loaded.active return None
            return loaded

        with patch("expense_tracker.services.bank_import_service.openpyxl.load_workbook", side_effect=load_with_none_active):
            parsed = self.importer.parse_file(xlsx_file)

        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0].transaction_type, "Credit")
        self.assertEqual(parsed[0].amount, 5000.0)
        self.assertEqual(parsed[0].previous_balance, 10000.0)
        self.assertEqual(parsed[1].transaction_type, "Debit")
        self.assertEqual(parsed[1].amount, 350.0)

    def test_excel_import_roundtrip_exported_ledger(self):
        """Ensure Excel files exported by ExportService import cleanly back with Credit/Debit & balances."""
        from expense_tracker.services.export_service import ExportService

        self.service.update_initial_balance(12000.0)
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-01", amount=1500.0, transaction_type="Credit",
            purpose="Bonus", payment_type="Personal", category="Salary & Income",
        ))
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-02", amount=400.0, transaction_type="Debit",
            purpose="Dinner", payment_type="Grandparent's Family", category="Food",
        ))
        txs, _ = self.service.calculate_ledger()
        xlsx_file = Path(self.temp_dir.name) / "exported.xlsx"
        ExportService.export_to_excel(xlsx_file, txs, self.service.get_settings(), self.service.get_dashboard_summary())

        parsed = self.importer.parse_file(xlsx_file)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0].transaction_type, "Credit")
        self.assertEqual(parsed[0].amount, 1500.0)
        self.assertEqual(parsed[1].transaction_type, "Debit")
        self.assertEqual(parsed[1].amount, 400.0)
        self.assertEqual(parsed[1].payment_type, "Grandparent's Family")
        self.assertEqual(parsed[1].category, "Food")

    def test_excel_import_strict_ooxml_fallback(self):
        """Ensure Strict Open XML .xlsx workbooks (where openpyxl sees 0 sheets) parse via XML fallback."""
        xlsx_file = Path(self.temp_dir.name) / "strict_statement.xlsx"
        with zipfile.ZipFile(xlsx_file, "w") as z:
            z.writestr(
                "[Content_Types].xml",
                '<?xml version="1.0"?>'
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                '<Default Extension="xml" ContentType="application/xml"/>'
                '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                "</Types>",
            )
            z.writestr(
                "_rels/.rels",
                '<?xml version="1.0"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
                "</Relationships>",
            )
            z.writestr(
                "xl/_rels/workbook.xml.rels",
                '<?xml version="1.0"?>'
                '<Relationships xmlns="http://purl.oclc.org/ooxml/officeDocument/relationships">'
                '<Relationship Id="rId1" Type="http://purl.oclc.org/ooxml/officeDocument/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
                "</Relationships>",
            )
            z.writestr(
                "xl/workbook.xml",
                '<?xml version="1.0"?>'
                '<workbook xmlns="http://purl.oclc.org/ooxml/spreadsheetml/main" '
                'xmlns:r="http://purl.oclc.org/ooxml/officeDocument/relationships">'
                '<sheets><sheet name="Statement" sheetId="1" r:id="rId1"/></sheets>'
                "</workbook>",
            )
            z.writestr(
                "xl/sharedStrings.xml",
                '<?xml version="1.0"?>'
                '<sst xmlns="http://purl.oclc.org/ooxml/spreadsheetml/main">'
                "<si><t>Txn Date</t></si>"
                "<si><t>Narration</t></si>"
                "<si><t>Debit</t></si>"
                "<si><t>Credit</t></si>"
                "<si><t>Balance</t></si>"
                "<si><t>Swiggy Dinner</t></si>"
                "</sst>",
            )
            z.writestr(
                "xl/styles.xml",
                '<?xml version="1.0"?>'
                '<styleSheet xmlns="http://purl.oclc.org/ooxml/spreadsheetml/main">'
                '<cellXfs count="2"><xf numFmtId="0"/><xf numFmtId="14"/></cellXfs>'
                "</styleSheet>",
            )
            z.writestr(
                "xl/worksheets/sheet1.xml",
                '<?xml version="1.0"?>'
                '<worksheet xmlns="http://purl.oclc.org/ooxml/spreadsheetml/main">'
                "<sheetData>"
                '<row r="1">'
                '<c r="A1" t="s"><v>0</v></c>'
                '<c r="B1" t="s"><v>1</v></c>'
                '<c r="C1" t="s"><v>2</v></c>'
                '<c r="D1" t="s"><v>3</v></c>'
                '<c r="E1" t="s"><v>4</v></c>'
                "</row>"
                '<row r="2">'
                '<c r="A2" t="d"><v>2026-11-01</v></c>'
                '<c r="B2" t="s"><v>5</v></c>'
                '<c r="C2"><v>420.5</v></c>'
                '<c r="E2"><v>9579.5</v></c>'
                "</row>"
                '<row r="3">'
                '<c r="A3" s="1"><v>46328</v></c>'
                '<c r="B3" t="inlineStr"><is><t>Salary Credit</t></is></c>'
                '<c r="D3"><v>5000</v></c>'
                '<c r="E3"><v>14579.5</v></c>'
                "</row>"
                "</sheetData>"
                "</worksheet>",
            )

        parsed = self.importer.parse_file(xlsx_file)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0].transaction_date, "2026-11-01")
        self.assertEqual(parsed[0].transaction_type, "Debit")
        self.assertEqual(parsed[0].amount, 420.5)
        self.assertEqual(parsed[0].purpose, "Food (Swiggy Dinner)")
        self.assertEqual(parsed[0].category, "Food")
        self.assertEqual(parsed[0].previous_balance, 10000.0)
        self.assertEqual(parsed[1].transaction_date, "2026-11-02")
        self.assertEqual(parsed[1].transaction_type, "Credit")
        self.assertEqual(parsed[1].amount, 5000.0)

    def test_excel_bank_quirks_banner_currency_styles_and_direction(self):
        """
        Verify .xlsx statements handle banner rows, Value Date vs Transaction Date,
        timestamped dates, Rs./Cr. numbers, [Red] currency format styles, and explicit Debit direction.
        """
        xlsx_file = Path(self.temp_dir.name) / "bank_quirks.xlsx"
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Bank Statement"
        # Banner rows that could trick naive header detectors
        ws.append(["Statement Date:", "01-11-2026 to 05-11-2026", "Account Details:", "Savings"])
        ws.append(["Currency:", "INR"])
        # Real table header with Value Date before Transaction Date
        ws.append(["S.No", "Value Date", "Transaction Date", "Remarks", "Withdrawal Amt", "Deposit Amt", "Balance"])
        ws.append([1, "02/11/2026", "01/11/2026 10:15:30", "Refund Reversal Charge", "Rs. 500.00", "", "Rs. 14,500.00 Cr."])
        c_amt = ws.cell(row=4, column=5)
        c_amt.number_format = "#,##0.00;[Red]-#,##0.00"
        ws.append([2, "03-Nov-26", "02-Nov-26 09:00 AM", "Salary Deposit", "", "5,000.00", "INR. 19,500.00 Cr."])
        wb.save(str(xlsx_file))
        wb.close()

        parsed = self.importer.parse_file(xlsx_file)
        self.assertEqual(len(parsed), 2)
        # Prefers Transaction Date (2026-11-01) over Value Date (2026-11-02)
        self.assertEqual(parsed[0].transaction_date, "2026-11-01")
        # Explicit Withdrawal column must NOT flip to Credit despite 'Refund' in remarks
        self.assertEqual(parsed[0].transaction_type, "Debit")
        self.assertEqual(parsed[0].amount, 500.0)
        self.assertEqual(parsed[0].previous_balance, 15000.0)
        self.assertEqual(parsed[1].transaction_date, "2026-11-02")
        self.assertEqual(parsed[1].transaction_type, "Credit")
        self.assertEqual(parsed[1].amount, 5000.0)

        # Also ensure XML fallback handles [Red] formatCode without turning floats into dates
        fallback_txs, found_sheets = self.importer._parse_xlsx_zip_fallback(xlsx_file)
        self.assertTrue(found_sheets)
        self.assertEqual(len(fallback_txs), 2)
        self.assertEqual(fallback_txs[0].amount, 500.0)
        self.assertEqual(fallback_txs[0].previous_balance, 15000.0)

    def test_duplicate_detection_preserves_distinct_refs_and_same_statement_repeats(self):
        """
        Verify repeat same-day/amount/prefix UPI txns with different reference IDs,
        identical rows without ref IDs, payment+reversal pairs sharing an RRN,
        and Value Date vs Transaction Date separation are all handled accurately.
        """
        xlsx_file = Path(self.temp_dir.name) / "dedup_and_dates.xlsx"
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["S No.", "Value Date", "Transaction Date", "Cheque Number", "Transaction Remarks", "Withdrawal Amount(INR)", "Deposit Amount(INR)", "Balance(INR)"])
        # Same day, amount, and first 45 chars, different trailing UPI ref hashes
        ws.append([1, "15/09/2026", "15/09/2026", None, "UPI/Khalidindi/XXasxn@ptys/Payment fr/YES BANK L/952398841732/IBLccbd0c651c804e9b83b9fedf812b9e1d", "50.00", "0.00", "8039.29"])
        ws.append([2, "15/09/2026", "15/09/2026", None, "UPI/Khalidindi/XXasxn@ptys/Payment fr/YES BANK L/825416718215/IBLa58a43e5d5fc42faa63c8ee1b8fbdc0e", "50.00", "0.00", "7989.29"])
        # Repeat Credit with same day/amount/prefix, distinct ref IDs
        ws.append([3, "22/11/2026", "22/11/2026", None, "UPI/VENKATESWA/XX7539@ptyes/Sent using/KARUR VYSA/319724639803/PTM4a77e2b619d3409d9c2160f765c3b5e7", "0.00", "2000.00", "9989.29"])
        ws.append([4, "22/11/2026", "22/11/2026", None, "UPI/VENKATESWA/XX7539@ptyes/Sent using/KARUR VYSA/319724680096/PTM453f2c876c3942bab69035b8f396870b", "0.00", "2000.00", "11989.29"])
        # Identical narration/amount/date with NO reference number inside same statement
        ws.append([5, "25/11/2026", "25/11/2026", None, "Cash Withdrawal Branch Counter", "100.00", "0.00", "11889.29"])
        ws.append([6, "25/11/2026", "25/11/2026", None, "Cash Withdrawal Branch Counter", "100.00", "0.00", "11789.29"])
        # Payment & reversal sharing same 12-digit RRN (Debit then Credit)
        ws.append([7, "26/11/2026", "26/11/2026", None, "VIN/ORACLE/20261126/631518834759/PAY", "250.00", "0.00", "11539.29"])
        ws.append([8, "26/11/2026", "26/11/2026", None, "VIN/PAYMNT RVSL/ORACLE/20261126/631518834759/", "0.00", "250.00", "11789.29"])
        # Value Date (29/09/2026) differs from Transaction Date (30/09/2026)
        ws.append([9, "29/09/2026", "30/09/2026", None, "180501502323:Int.Pd:30-06-2026 to 29-09-2026", "0.00", "71.00", "11860.29"])
        wb.save(str(xlsx_file))
        wb.close()

        parsed = self.importer.parse_file(xlsx_file)
        self.assertEqual(len(parsed), 9)

        imported1, skipped1 = self.importer.import_transactions(parsed, skip_duplicates=True)
        self.assertEqual(imported1, 9)
        self.assertEqual(skipped1, 0)

        # Re-importing same file should skip all 9 without adding duplicates
        imported2, skipped2 = self.importer.import_transactions(parsed, skip_duplicates=True)
        self.assertEqual(imported2, 0)
        self.assertEqual(skipped2, 9)

        ledger, _ = self.service.calculate_ledger()
        self.assertEqual(len(ledger), 9)
        self.assertEqual(ledger[0].reference_number, "IBLccbd0c651c804e9b83b9fedf812b9e1d")
        self.assertEqual(ledger[1].reference_number, "IBLa58a43e5d5fc42faa63c8ee1b8fbdc0e")
        # S.No 212 pattern uses Transaction Date (2026-09-30) and preserves Value Date (2026-09-29)
        int_tx = [t for t in ledger if abs(t.amount - 71.0) < 0.01][0]
        self.assertEqual(int_tx.transaction_date, "2026-09-30")
        self.assertEqual(int_tx.value_date, "2026-09-29")

    def test_non_destructive_schema_migration_adds_value_date_and_reference(self):
        """Existing DB missing value_date and reference_number migrates safely preserving all rows."""
        import sqlite3
        legacy_db_path = Path(self.temp_dir.name) / "existing_v2.db"
        conn = sqlite3.connect(str(legacy_db_path))
        conn.execute(
            """
            CREATE TABLE settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                initial_balance REAL NOT NULL,
                currency TEXT NOT NULL,
                currency_code TEXT NOT NULL,
                theme TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            INSERT INTO settings VALUES (1, 5000.0, '₹', 'INR', 'light', '2026-09-01T00:00:00', '2026-09-01T00:00:00');
            """
        )
        conn.execute(
            """
            CREATE TABLE transactions (
                transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
                transaction_date TEXT NOT NULL,
                amount REAL NOT NULL CHECK (amount > 0),
                transaction_type TEXT NOT NULL CHECK (transaction_type IN ('Credit', 'Debit')),
                purpose TEXT NOT NULL,
                payment_type TEXT NOT NULL DEFAULT 'Personal',
                category TEXT NOT NULL DEFAULT 'Other',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            INSERT INTO transactions (transaction_date, amount, transaction_type, purpose, payment_type, category, created_at, updated_at)
            VALUES ('2026-09-01', 120.0, 'Debit', 'Existing Row', 'Personal', 'Food', '2026-09-01T10:00:00', '2026-09-01T10:00:00');
            """
        )
        conn.commit()
        conn.close()

        migrated_db = DatabaseManager(legacy_db_path)
        rows = migrated_db.get_all_raw_transactions()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].purpose, "Existing Row")
        self.assertIsNone(rows[0].value_date)
        self.assertIsNone(rows[0].reference_number)


if __name__ == "__main__":
    unittest.main()


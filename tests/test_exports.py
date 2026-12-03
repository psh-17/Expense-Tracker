"""
Tests for export service (Excel with formulas, CSV, ReportLab PDF).
"""

import tempfile
import unittest
from pathlib import Path

from expense_tracker.models.database import DatabaseManager
from expense_tracker.models.transaction import Transaction
from expense_tracker.services.export_service import ExportService
from expense_tracker.services.ledger_service import LedgerService


class TestExportService(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"
        self.db = DatabaseManager(self.db_path)
        self.service = LedgerService(self.db)

        # Seed sample data
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-01",
            amount=220.0,
            transaction_type="Credit",
            purpose="Bonus",
            payment_type="Personal",
            category="Salary & Income",
        ))
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-02",
            amount=500.0,
            transaction_type="Debit",
            purpose="Groceries",
            payment_type="Grandparent's Family",
            category="Groceries",
        ))

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_csv_export(self):
        csv_file = Path(self.temp_dir.name) / "export.csv"
        txs, _ = self.service.calculate_ledger()
        ExportService.export_to_csv(csv_file, txs, 10580.0)
        self.assertTrue(csv_file.exists())
        self.assertGreater(csv_file.stat().st_size, 50)

    def test_excel_export_with_formulas(self):
        import openpyxl

        xlsx_file = Path(self.temp_dir.name) / "export.xlsx"
        txs, _ = self.service.calculate_ledger()
        txs[0].value_date = "2026-10-31"
        txs[0].reference_number = "REF123456789"
        settings = self.service.get_settings()
        summary = self.service.get_dashboard_summary()
        ExportService.export_to_excel(xlsx_file, txs, settings, summary)
        self.assertTrue(xlsx_file.exists())
        self.assertGreater(xlsx_file.stat().st_size, 500)

        # Verify summary cards and running balances contain computed numeric values (data_only=True)
        wb = openpyxl.load_workbook(str(xlsx_file), data_only=True)
        ws = wb.active
        self.assertEqual(ws["A5"].value, 10580.0)
        self.assertEqual(ws["B5"].value, 220.0)
        self.assertEqual(ws["C5"].value, 500.0)
        self.assertEqual(ws["D5"].value, 10300.0)
        # Row 8: Credit 220 from 10580 -> 10800
        self.assertEqual(ws.cell(8, 2).value, "2026-11-01")
        self.assertEqual(ws.cell(8, 8).value, 10580.0)
        self.assertEqual(ws.cell(8, 9).value, 10800.0)
        self.assertEqual(ws.cell(8, 10).value, "2026-10-31")
        self.assertEqual(ws.cell(8, 11).value, "REF123456789")
        # Row 9: Debit 500 from 10800 -> 10300
        self.assertEqual(ws.cell(9, 8).value, 10800.0)
        self.assertEqual(ws.cell(9, 9).value, 10300.0)
        wb.close()

    def test_pdf_export(self):
        pdf_file = Path(self.temp_dir.name) / "export.pdf"
        txs, _ = self.service.calculate_ledger()
        settings = self.service.get_settings()
        summary = self.service.get_dashboard_summary()
        ExportService.export_to_pdf(pdf_file, txs, settings, summary)
        self.assertTrue(pdf_file.exists())
        self.assertGreater(pdf_file.stat().st_size, 1000)


if __name__ == "__main__":
    unittest.main()


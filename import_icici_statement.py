"""
Importer script for Pingali Sai Harshith's ICICI Bank Statement
Period: November 1, 2026 - November 11, 2026
Account: 180501502323
"""

from pathlib import Path
from expense_tracker.config import get_default_database_path
from expense_tracker.models.database import DatabaseManager
from expense_tracker.models.transaction import Transaction
from expense_tracker.services.export_service import ExportService
from expense_tracker.services.ledger_service import LedgerService
from expense_tracker.utils.categorizer import infer_category_from_text


ICICI_TRANSACTIONS = [
    # Page 1
    {"s_no": 1, "date": "2026-11-01", "desc": "DEEPTHI VA (UPI/DEEPTHI VA)", "type": "Credit", "amount": 220.00, "cat": "Personal"},
    {"s_no": 2, "date": "2026-11-01", "desc": "Melting ca (Food / Cafe)", "type": "Debit", "amount": 420.00, "cat": "Personal"},
    {"s_no": 3, "date": "2026-11-01", "desc": "New Pump 8 (Fuel / Petrol)", "type": "Debit", "amount": 100.00, "cat": "Personal"},
    {"s_no": 4, "date": "2026-11-02", "desc": "GARUDA FIL (Fuel / Petrol)", "type": "Debit", "amount": 100.00, "cat": "Personal"},
    {"s_no": 5, "date": "2026-11-02", "desc": "RAM STATIO (Stationery & Supplies)", "type": "Debit", "amount": 83.00, "cat": "Family"},
    {"s_no": 6, "date": "2026-11-02", "desc": "Mrs Nagala (UPI Transfer)", "type": "Debit", "amount": 10.00, "cat": "Personal"},
    {"s_no": 7, "date": "2026-11-02", "desc": "REDDY SHET (UPI Payment)", "type": "Debit", "amount": 150.00, "cat": "Personal"},
    {"s_no": 8, "date": "2026-11-02", "desc": "Mithun Kum (UPI Transfer)", "type": "Debit", "amount": 100.00, "cat": "Personal"},
    {"s_no": 9, "date": "2026-11-03", "desc": "MS SOMNATH (UPI Payment)", "type": "Debit", "amount": 95.00, "cat": "Personal"},
    {"s_no": 10, "date": "2026-11-03", "desc": "GARUDA FIL (Fuel / Petrol)", "type": "Debit", "amount": 130.00, "cat": "Personal"},

    # Page 2
    {"s_no": 11, "date": "2026-11-03", "desc": "ZEPTO (Quick Groceries)", "type": "Debit", "amount": 149.00, "cat": "Family"},
    {"s_no": 12, "date": "2026-11-03", "desc": "Ram Statio (Stationery)", "type": "Debit", "amount": 85.00, "cat": "Family"},
    {"s_no": 13, "date": "2026-11-04", "desc": "Zepto (Household Groceries)", "type": "Debit", "amount": 229.50, "cat": "Family"},
    {"s_no": 14, "date": "2026-11-04", "desc": "SRI SHUBHA (UPI Payment)", "type": "Debit", "amount": 30.00, "cat": "Personal"},
    {"s_no": 15, "date": "2026-11-04", "desc": "ADAPA KRIS (UPI Payment)", "type": "Debit", "amount": 80.00, "cat": "Personal"},
    {"s_no": 16, "date": "2026-11-04", "desc": "Pradyun Sa (Payment to TriOTech)", "type": "Debit", "amount": 500.00, "cat": "Personal"},
    {"s_no": 17, "date": "2026-11-04", "desc": "SANTHOSH M (UPI Payment)", "type": "Debit", "amount": 50.00, "cat": "Personal"},
    {"s_no": 18, "date": "2026-11-04", "desc": "TENUGU SHA (UPI Payment)", "type": "Debit", "amount": 260.00, "cat": "Personal"},
    {"s_no": 19, "date": "2026-11-04", "desc": "Khalidindi (UPI Payment)", "type": "Debit", "amount": 60.00, "cat": "Personal"},
    {"s_no": 20, "date": "2026-11-04", "desc": "MS SOMNATH (UPI Payment)", "type": "Debit", "amount": 50.00, "cat": "Personal"},
    {"s_no": 21, "date": "2026-11-04", "desc": "MS SOMNATH (UPI Payment)", "type": "Debit", "amount": 40.00, "cat": "Personal"},
    {"s_no": 22, "date": "2026-11-05", "desc": "Pushpa Dev (UPI Payment)", "type": "Debit", "amount": 20.00, "cat": "Personal"},
    {"s_no": 23, "date": "2026-11-05", "desc": "Khalidindi (UPI Payment)", "type": "Debit", "amount": 170.00, "cat": "Personal"},
    {"s_no": 24, "date": "2026-11-05", "desc": "DEEPTHI VA (Deposit / Income)", "type": "Credit", "amount": 150.00, "cat": "Personal"},

    # Page 3
    {"s_no": 25, "date": "2026-11-05", "desc": "KOSURI VIN (Pay to Bha/UNITY)", "type": "Debit", "amount": 490.00, "cat": "Family"},
    {"s_no": 26, "date": "2026-11-05", "desc": "APOLLO PHA (Medicines & Pharmacy)", "type": "Debit", "amount": 200.01, "cat": "Family"},
    {"s_no": 27, "date": "2026-11-06", "desc": "OpenAI LLC (Subscription Mandate)", "type": "Debit", "amount": 99.00, "cat": "Personal"},
    {"s_no": 28, "date": "2026-11-06", "desc": "Kalidindi (UPI Payment)", "type": "Debit", "amount": 50.00, "cat": "Personal"},
    {"s_no": 29, "date": "2026-11-06", "desc": "KONNE INDU (UPI Payment)", "type": "Debit", "amount": 300.00, "cat": "Personal"},
    {"s_no": 30, "date": "2026-11-06", "desc": "AVENUE SUP (DMart Monthly Groceries)", "type": "Debit", "amount": 4304.03, "cat": "Family"},
    {"s_no": 31, "date": "2026-11-06", "desc": "PINGALI SR (Credit Deposit)", "type": "Credit", "amount": 4350.00, "cat": "Family"},
    {"s_no": 32, "date": "2026-11-07", "desc": "Harshit Ti (UPI Transfer)", "type": "Debit", "amount": 100.00, "cat": "Personal"},
    {"s_no": 33, "date": "2026-11-07", "desc": "Harshit Ti (UPI Transfer)", "type": "Debit", "amount": 140.00, "cat": "Personal"},
    {"s_no": 34, "date": "2026-11-07", "desc": "Srinivasar (UPI Payment)", "type": "Debit", "amount": 50.00, "cat": "Personal"},
    {"s_no": 35, "date": "2026-11-07", "desc": "R LAKSHMI (Tiffins & Food Credit)", "type": "Credit", "amount": 200.00, "cat": "Personal"},
    {"s_no": 36, "date": "2026-11-07", "desc": "Surapaneni (UPI Transfer Credit)", "type": "Credit", "amount": 315.00, "cat": "Personal"},
    {"s_no": 37, "date": "2026-11-07", "desc": "Kaja Sidhi (UPI Transfer Credit)", "type": "Credit", "amount": 315.00, "cat": "Personal"},
    {"s_no": 38, "date": "2026-11-07", "desc": "KURAMA SUH (UPI Transfer Credit)", "type": "Credit", "amount": 315.00, "cat": "Personal"},
    {"s_no": 39, "date": "2026-11-07", "desc": "RAVULA SID (UPI Transfer Credit)", "type": "Credit", "amount": 315.00, "cat": "Personal"},

    # Page 4
    {"s_no": 40, "date": "2026-11-07", "desc": "GOLDEN HAN (Restaurant / Food Outing)", "type": "Debit", "amount": 2205.00, "cat": "Family"},
    {"s_no": 41, "date": "2026-11-07", "desc": "MOHAN TIFF (Tiffins & Snacks)", "type": "Debit", "amount": 60.00, "cat": "Personal"},
    {"s_no": 42, "date": "2026-11-07", "desc": "DEEPTHI VA (Deposit Credit)", "type": "Credit", "amount": 600.00, "cat": "Personal"},
    {"s_no": 43, "date": "2026-11-08", "desc": "HAMEED KHA (Verified Payment)", "type": "Debit", "amount": 850.00, "cat": "Personal"},
    {"s_no": 44, "date": "2026-11-08", "desc": "Mokala Sha (UPI Payment)", "type": "Debit", "amount": 140.00, "cat": "Personal"},
    {"s_no": 45, "date": "2026-11-09", "desc": "Challa Sud (UPI Transfer Credit)", "type": "Credit", "amount": 315.00, "cat": "Personal"},
    {"s_no": 46, "date": "2026-11-09", "desc": "Gadikota P (UPI Payment)", "type": "Debit", "amount": 50.00, "cat": "Personal"},
    {"s_no": 47, "date": "2026-11-09", "desc": "ZOMATO LTD (Food Delivery)", "type": "Debit", "amount": 322.19, "cat": "Personal"},
    {"s_no": 48, "date": "2026-11-09", "desc": "PUMP 4 gar (Fuel / Petrol)", "type": "Debit", "amount": 73.29, "cat": "Personal"},
    {"s_no": 49, "date": "2026-11-09", "desc": "MS SOMNATH (UPI Payment)", "type": "Debit", "amount": 110.00, "cat": "Personal"},
    {"s_no": 50, "date": "2026-11-10", "desc": "VUTUKURU K (UPI Payment)", "type": "Debit", "amount": 80.00, "cat": "Personal"},
    {"s_no": 51, "date": "2026-11-10", "desc": "Mrs Anita (UPI Payment)", "type": "Debit", "amount": 70.00, "cat": "Personal"},
    {"s_no": 52, "date": "2026-11-10", "desc": "ANISETTI V (UPI Payment)", "type": "Debit", "amount": 50.00, "cat": "Personal"},
    {"s_no": 53, "date": "2026-11-10", "desc": "MAYURI NAG (UPI Payment)", "type": "Debit", "amount": 450.00, "cat": "Personal"},

    # Page 5
    {"s_no": 54, "date": "2026-11-10", "desc": "APOLLO PHA (Medicines & Pharmacy)", "type": "Debit", "amount": 82.00, "cat": "Family"},
    {"s_no": 55, "date": "2026-11-10", "desc": "PRABHAKARA (Credit Deposit)", "type": "Credit", "amount": 1117.00, "cat": "Personal"},
    {"s_no": 56, "date": "2026-11-10", "desc": "RAM STATIO (Stationery & Supplies)", "type": "Debit", "amount": 166.00, "cat": "Family"},
    {"s_no": 57, "date": "2026-11-10", "desc": "SPOTIFY (Music Streaming Subscription)", "type": "Debit", "amount": 69.00, "cat": "Personal"},
]


def load_icici_transactions(db_path: Path = None):
    db = DatabaseManager(db_path)
    service = LedgerService(db)

    # Initial balance from bank statement: 10,800.42 - 220.00 = 10,580.42
    initial_balance = 10580.42
    service.update_initial_balance(initial_balance)

    # Clear current transactions table to populate fresh exact bank ledger
    with db.transaction() as cur:
        cur.execute("DELETE FROM transactions;")

    # Insert all 57 transactions
    for item in ICICI_TRANSACTIONS:
        tx = Transaction(
            transaction_date=item["date"],
            amount=item["amount"],
            transaction_type=item["type"],
            purpose=item["desc"],
            payment_type=item["cat"],
            category=infer_category_from_text(item["desc"], item["type"]),
        )
        service.add_transaction(tx)

    ledger, final_balance = service.calculate_ledger()
    print(f"✅ Loaded {len(ledger)} transactions from ICICI statement.")
    print(f"📊 Starting Initial Balance: ₹{initial_balance:,.2f}")
    print(f"💰 Final Calculated Net Balance: ₹{final_balance:,.2f} (Expected from statement: ₹5,370.40)")

    # Export a mirror Excel and CSV in project directory
    base_dir = Path(__file__).resolve().parent
    excel_path = base_dir / "ICICI_Bank_Statement_Nov2026.xlsx"
    csv_path = base_dir / "ICICI_Bank_Statement_Nov2026.csv"
    summary = service.get_dashboard_summary()
    settings = service.get_settings()
    ExportService.export_to_excel(excel_path, ledger, settings, summary)
    ExportService.export_to_csv(csv_path, ledger, initial_balance)
    print(f"📁 Mirror Excel saved to: {excel_path}")
    print(f"📁 Mirror CSV saved to: {csv_path}")


if __name__ == "__main__":
    load_icici_transactions()


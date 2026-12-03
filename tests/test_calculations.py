"""
Unit tests for running balance calculation, initial balance updates, and edge cases.
"""

import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

from expense_tracker.models.database import DatabaseManager
from expense_tracker.models.transaction import Transaction
from expense_tracker.services.ledger_service import LedgerService


class TestRunningBalanceCalculation(unittest.TestCase):
    def setUp(self):
        # Create temporary database file
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_tracker.db"
        self.db = DatabaseManager(self.db_path)
        self.service = LedgerService(self.db)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_prompt_exact_example(self):
        """
        Verify the exact scenario specified in Requirement 5:
        Initial Balance = ₹10,580
        S.No 1 | 220   | Credit | Previous: 10,580 | Net: 10,800
        S.No 2 | 500   | Debit  | Previous: 10,800 | Net: 10,300
        S.No 3 | 1,000 | Credit | Previous: 10,300 | Net: 11,300
        S.No 4 | 300   | Debit  | Previous: 11,300 | Net: 11,000
        """
        # Ensure initial balance is 10580.0
        self.assertEqual(self.service.get_settings().initial_balance, 10580.0)

        # Insert transactions in order
        t1_id = self.service.add_transaction(Transaction(
            transaction_date="2026-11-01",
            amount=220.0,
            transaction_type="Credit",
            purpose="Bonus",
            payment_type="Personal",
            category="Salary & Income",
        ))
        t2_id = self.service.add_transaction(Transaction(
            transaction_date="2026-11-02",
            amount=500.0,
            transaction_type="Debit",
            purpose="Groceries",
            payment_type="Family",
            category="Groceries",
        ))
        t3_id = self.service.add_transaction(Transaction(
            transaction_date="2026-11-03",
            amount=1000.0,
            transaction_type="Credit",
            purpose="Freelance",
            payment_type="Personal",
            category="Salary & Income",
        ))
        t4_id = self.service.add_transaction(Transaction(
            transaction_date="2026-11-04",
            amount=300.0,
            transaction_type="Debit",
            purpose="Dinner",
            payment_type="Grandparent's Family",
            category="Food",
        ))

        ledger, current_balance = self.service.calculate_ledger()

        self.assertEqual(len(ledger), 4)

        # Check Tx 1
        self.assertEqual(ledger[0].s_no, 1)
        self.assertEqual(ledger[0].amount, 220.0)
        self.assertEqual(ledger[0].previous_balance, 10580.0)
        self.assertEqual(ledger[0].net_balance, 10800.0)

        # Check Tx 2
        self.assertEqual(ledger[1].s_no, 2)
        self.assertEqual(ledger[1].amount, 500.0)
        self.assertEqual(ledger[1].previous_balance, 10800.0)
        self.assertEqual(ledger[1].net_balance, 10300.0)

        # Check Tx 3
        self.assertEqual(ledger[2].s_no, 3)
        self.assertEqual(ledger[2].amount, 1000.0)
        self.assertEqual(ledger[2].previous_balance, 10300.0)
        self.assertEqual(ledger[2].net_balance, 11300.0)

        # Check Tx 4
        self.assertEqual(ledger[3].s_no, 4)
        self.assertEqual(ledger[3].amount, 300.0)
        self.assertEqual(ledger[3].previous_balance, 11300.0)
        self.assertEqual(ledger[3].net_balance, 11000.0)

        # Check Final current balance
        self.assertEqual(current_balance, 11000.0)

        # Dashboard summary verification
        summary = self.service.get_dashboard_summary()
        self.assertEqual(summary["initial_balance"], 10580.0)
        self.assertEqual(summary["total_credits"], 1220.0)
        self.assertEqual(summary["total_debits"], 800.0)
        self.assertEqual(summary["current_net_balance"], 11000.0)
        self.assertEqual(summary["total_personal_expenses"], 0.0)
        self.assertEqual(summary["total_family_expenses"], 500.0)
        self.assertEqual(summary["total_grandparents_expenses"], 300.0)
        self.assertEqual(summary["category_expenses"]["Groceries"], 500.0)
        self.assertEqual(summary["category_expenses"]["Food"], 300.0)

    def test_recalculation_after_initial_balance_change(self):
        """When initial balance changes, all running balances must update dynamically."""
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-01",
            amount=500.0,
            transaction_type="Credit",
            purpose="Deposit",
            payment_type="Personal",
            category="Banking",
        ))
        ledger, cur = self.service.calculate_ledger()
        self.assertEqual(ledger[0].previous_balance, 10580.0)
        self.assertEqual(ledger[0].net_balance, 11080.0)

        # Change initial balance to 20000.0
        self.service.update_initial_balance(20000.0)
        ledger2, cur2 = self.service.calculate_ledger()
        self.assertEqual(ledger2[0].previous_balance, 20000.0)
        self.assertEqual(ledger2[0].net_balance, 20500.0)
        self.assertEqual(cur2, 20500.0)

    def test_recalculation_after_edit_and_delete(self):
        """When a middle transaction is edited or deleted, downstream balances update."""
        t1 = self.service.add_transaction(Transaction(
            transaction_date="2026-11-01", amount=100.0, transaction_type="Credit", purpose="1",
            payment_type="Personal", category="Banking"
        ))
        t2 = self.service.add_transaction(Transaction(
            transaction_date="2026-11-02", amount=200.0, transaction_type="Debit", purpose="2",
            payment_type="Family", category="Food"
        ))
        t3 = self.service.add_transaction(Transaction(
            transaction_date="2026-11-03", amount=300.0, transaction_type="Credit", purpose="3",
            payment_type="Grandparent's Family", category="Transfers"
        ))

        # Initial balance 10580
        # +100 -> 10680
        # -200 -> 10480
        # +300 -> 10780
        ledger, _ = self.service.calculate_ledger()
        self.assertEqual(ledger[2].net_balance, 10780.0)

        # Delete middle transaction (t2: -200)
        self.service.delete_transaction(t2)
        ledger_after_del, cur = self.service.calculate_ledger()
        self.assertEqual(len(ledger_after_del), 2)
        # 10580 + 100 = 10680, then 10680 + 300 = 10980
        self.assertEqual(ledger_after_del[1].previous_balance, 10680.0)
        self.assertEqual(ledger_after_del[1].net_balance, 10980.0)
        self.assertEqual(cur, 10980.0)

    def test_monthly_summary_calculation(self):
        """Verify month-wise stats breakdown: income, expenses, cash flow, payment types."""
        # October Tx
        self.service.add_transaction(Transaction(
            transaction_date="2026-10-15", amount=5000.0, transaction_type="Credit", purpose="Salary",
            payment_type="Personal", category="Salary & Income"
        ))
        self.service.add_transaction(Transaction(
            transaction_date="2026-10-20", amount=2000.0, transaction_type="Debit", purpose="Rent",
            payment_type="Family", category="Housing & Rent"
        ))
        # November Txs
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-01", amount=1000.0, transaction_type="Credit", purpose="Bonus",
            payment_type="Personal", category="Salary & Income"
        ))
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-05", amount=400.0, transaction_type="Debit", purpose="Food",
            payment_type="Personal", category="Food"
        ))
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-10", amount=400.0, transaction_type="Debit", purpose="Groceries",
            payment_type="Family", category="Groceries"
        ))
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-12", amount=200.0, transaction_type="Debit", purpose="Movie Tickets",
            payment_type="Grandparent's Family", category="Entertainment"
        ))

        available = self.service.get_available_months()
        self.assertIn("2026-10", available)
        self.assertIn("2026-11", available)

        # Check November stats
        nov_stat = self.service.get_monthly_summary("2026-11")
        self.assertEqual(nov_stat["month_name"], "November 2026")
        self.assertEqual(nov_stat["total_credits"], 1000.0)
        self.assertEqual(nov_stat["total_debits"], 1000.0)
        self.assertEqual(nov_stat["net_cash_flow"], 0.0)
        self.assertEqual(nov_stat["total_personal_expenses"], 400.0)
        self.assertEqual(nov_stat["total_family_expenses"], 400.0)
        self.assertEqual(nov_stat["total_grandparents_expenses"], 200.0)
        self.assertEqual(nov_stat["transaction_count"], 4)
        self.assertEqual(nov_stat["personal_pct"], 40.0)
        self.assertEqual(nov_stat["family_pct"], 40.0)
        self.assertEqual(nov_stat["grandparents_pct"], 20.0)

        # Filtering by payment_type and category
        gf_list = self.service.get_filtered_ledger(payment_type="Grandparent's Family")
        self.assertEqual(len(gf_list), 1)
        self.assertEqual(gf_list[0].category, "Entertainment")

        ent_list = self.service.get_filtered_ledger(category="Entertainment")
        self.assertEqual(len(ent_list), 1)
        self.assertEqual(ent_list[0].purpose, "Movie Tickets")

    def test_legacy_schema_migration(self):
        """Ensure legacy DBs with Personal/Family in 'category' migrate cleanly."""
        legacy_path = Path(self.temp_dir.name) / "legacy.db"
        conn = sqlite3.connect(str(legacy_path))
        conn.execute(
            """
            CREATE TABLE settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                initial_balance REAL NOT NULL DEFAULT 10580.0,
                currency TEXT NOT NULL DEFAULT '₹',
                currency_code TEXT NOT NULL DEFAULT 'INR',
                theme TEXT NOT NULL DEFAULT 'light',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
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
                category TEXT NOT NULL CHECK (category IN ('Personal', 'Family')),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            "INSERT INTO settings VALUES (1, 10580.0, '₹', 'INR', 'light', '2026-01-01', '2026-01-01');"
        )
        conn.execute(
            "INSERT INTO transactions VALUES (1, '2026-11-01', 250.0, 'Debit', 'Zomato Food Order', 'Personal', '2026-01-01', '2026-01-01');"
        )
        conn.execute(
            "INSERT INTO transactions VALUES (2, '2026-11-02', 500.0, 'Debit', 'Zepto Groceries', 'Family', '2026-01-01', '2026-01-01');"
        )
        conn.commit()
        conn.close()

        migrated_db = DatabaseManager(legacy_path)
        migrated_service = LedgerService(migrated_db)
        rows, _ = migrated_service.calculate_ledger()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0].payment_type, "Personal")
        self.assertEqual(rows[0].category, "Food")
        self.assertEqual(rows[1].payment_type, "Family")
        self.assertEqual(rows[1].category, "Groceries")

        # Verify Grandparent's Family can now be inserted after migration
        new_id = migrated_service.add_transaction(Transaction(
            transaction_date="2026-11-03",
            amount=1000.0,
            transaction_type="Debit",
            purpose="Apollo Medicines",
            payment_type="Grandparent's Family",
            category="Healthcare",
        ))
        self.assertGreater(new_id, 0)

    def test_custom_category_crud_and_reassignment(self):
        """Verify adding, rejecting duplicates/defaults, and deleting custom categories."""
        cats = self.service.get_categories()
        self.assertIn("Food", cats)
        self.assertIn("Banking", cats)
        self.assertIn("Entertainment", cats)
        self.assertEqual(cats[-1], "Other")

        added = self.service.add_category("  Travel  ")
        self.assertEqual(added, "Travel")
        cats_after = self.service.get_categories()
        self.assertIn("Travel", cats_after)
        self.assertEqual(cats_after[-1], "Other")

        # Reject duplicate (case-insensitive) and invalid names
        with self.assertRaises(ValueError):
            self.service.add_category("travel")
        with self.assertRaises(ValueError):
            self.service.add_category("All")
        with self.assertRaises(ValueError):
            self.service.add_category("   ")

        # Cannot delete built-in default category
        with self.assertRaises(ValueError):
            self.service.delete_category("Food")

        # Assign a transaction to custom category, then delete custom category -> moves to 'Other'
        tx_id = self.service.add_transaction(Transaction(
            transaction_date="2026-11-15",
            amount=1200.0,
            transaction_type="Debit",
            purpose="Train Ticket",
            payment_type="Personal",
            category="Travel",
        ))
        self.assertTrue(self.service.delete_category("Travel"))
        self.assertNotIn("Travel", self.service.get_categories())
        reassigned_tx = self.service.get_transaction(tx_id)
        self.assertEqual(reassigned_tx.category, "Other")

    def test_bulk_update_and_delete_recalculates_balances(self):
        """Verify bulk updating payment_type/category and bulk deleting recalculates ledger."""
        t1 = self.service.add_transaction(Transaction(
            transaction_date="2026-11-01", amount=1000.0, transaction_type="Credit",
            purpose="Bonus", payment_type="Personal", category="Salary & Income",
        ))
        t2 = self.service.add_transaction(Transaction(
            transaction_date="2026-11-02", amount=200.0, transaction_type="Debit",
            purpose="Snack", payment_type="Personal", category="Food",
        ))
        t3 = self.service.add_transaction(Transaction(
            transaction_date="2026-11-03", amount=300.0, transaction_type="Debit",
            purpose="Cab", payment_type="Personal", category="Transport",
        ))
        t4 = self.service.add_transaction(Transaction(
            transaction_date="2026-11-04", amount=500.0, transaction_type="Debit",
            purpose="Bills", payment_type="Family", category="Utilities",
        ))

        updated = self.service.update_transactions_bulk(
            [t2, t3],
            payment_type="Grandparent's Family",
            category="Entertainment",
        )
        self.assertEqual(updated, 2)
        self.assertEqual(self.service.get_transaction(t2).payment_type, "Grandparent's Family")
        self.assertEqual(self.service.get_transaction(t3).category, "Entertainment")
        self.assertEqual(self.service.get_transaction(t1).payment_type, "Personal")

        deleted = self.service.delete_transactions_bulk([t1, t3])
        self.assertEqual(deleted, 2)
        ledger, cur_bal = self.service.calculate_ledger()
        self.assertEqual(len(ledger), 2)
        # Initial 10580 - 200 (t2) - 500 (t4) = 9880
        self.assertEqual(ledger[0].s_no, 1)
        self.assertEqual(ledger[0].net_balance, 10380.0)
        self.assertEqual(ledger[1].s_no, 2)
        self.assertEqual(ledger[1].net_balance, 9880.0)
        self.assertEqual(cur_bal, 9880.0)

    def test_first_transaction_previous_balance_sets_initial_balance(self):
        """When storing the first transaction with previous_balance, initial_balance updates."""
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-01",
            amount=500.0,
            transaction_type="Debit",
            purpose="Opening Expense",
            payment_type="Personal",
            category="Food",
            previous_balance=12000.0,
        ))
        self.assertEqual(self.service.get_settings().initial_balance, 12000.0)

        # Second transaction should not overwrite initial_balance
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-02",
            amount=200.0,
            transaction_type="Credit",
            purpose="Refund",
            payment_type="Personal",
            category="Banking",
            previous_balance=999.0,
        ))
        self.assertEqual(self.service.get_settings().initial_balance, 12000.0)
        ledger, cur_bal = self.service.calculate_ledger()
        self.assertEqual(ledger[0].previous_balance, 12000.0)
        self.assertEqual(ledger[0].net_balance, 11500.0)
        self.assertEqual(cur_bal, 11700.0)

    def test_analytics_payment_type_credits_debits_breakdown(self):
        """Verify analytics returns Credits vs Debits breakdown for every Type of Payment."""
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-01", amount=5000.0, transaction_type="Credit",
            purpose="Salary", payment_type="Personal", category="Salary & Income",
        ))
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-02", amount=1200.0, transaction_type="Debit",
            purpose="Dinner", payment_type="Personal", category="Food",
        ))
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-03", amount=2000.0, transaction_type="Credit",
            purpose="Family Pool", payment_type="Family", category="Banking",
        ))
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-04", amount=2500.0, transaction_type="Debit",
            purpose="Groceries", payment_type="Family", category="Groceries",
        ))
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-05", amount=800.0, transaction_type="Debit",
            purpose="Medicines", payment_type="Grandparent's Family", category="Healthcare",
        ))

        analytics = self.service.get_analytics_data()
        bd = analytics["payment_type_breakdown"]
        self.assertEqual(bd["Personal"]["credits"], 5000.0)
        self.assertEqual(bd["Personal"]["debits"], 1200.0)
        self.assertEqual(bd["Personal"]["net"], 3800.0)
        self.assertEqual(bd["Personal"]["credit_count"], 1)
        self.assertEqual(bd["Personal"]["debit_count"], 1)

        self.assertEqual(bd["Family"]["credits"], 2000.0)
        self.assertEqual(bd["Family"]["debits"], 2500.0)
        self.assertEqual(bd["Family"]["net"], -500.0)

        self.assertEqual(bd["Grandparent's Family"]["credits"], 0.0)
        self.assertEqual(bd["Grandparent's Family"]["debits"], 800.0)
        self.assertEqual(bd["Grandparent's Family"]["net"], -800.0)

    def test_cash_wallet_separate_ledger_and_analytics_integration(self):
        """Cash ledger tracks cash balances separately while integrating into combined Calendar/Analytics."""
        self.service.update_initial_balance(10000.0)
        self.service.update_cash_initial_balance(2500.0)

        self.service.add_transaction(Transaction(
            transaction_date="2026-11-01", amount=1000.0, transaction_type="Debit",
            purpose="Online Shopping", payment_type="Personal", category="Shopping", source="Account",
        ))
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-01", amount=300.0, transaction_type="Debit",
            purpose="Auto Ride", payment_type="Personal", category="Transport", source="Cash",
        ))
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-02", amount=500.0, transaction_type="Credit",
            purpose="Cash from ATM", payment_type="Personal", category="Banking", source="Cash",
        ))

        acc_txs, acc_bal = self.service.calculate_ledger(source="Account")
        cash_txs, cash_bal = self.service.calculate_ledger(source="Cash")
        all_txs, combined_bal = self.service.calculate_ledger(source="All")

        self.assertEqual(len(acc_txs), 1)
        self.assertEqual(acc_bal, 9000.0)
        self.assertEqual(len(cash_txs), 2)
        self.assertEqual(cash_txs[0].previous_balance, 2500.0)
        self.assertEqual(cash_txs[0].net_balance, 2200.0)
        self.assertEqual(cash_txs[1].net_balance, 2700.0)
        self.assertEqual(cash_bal, 2700.0)
        self.assertEqual(len(all_txs), 3)
        self.assertEqual(combined_bal, 11700.0)

        # Combined Analytics includes both Account and Cash
        ana_all = self.service.get_analytics_data(source="All")
        self.assertEqual(sum(ana_all["monthly_expenses"]), 1300.0)
        self.assertEqual(sum(ana_all["monthly_incomes"]), 500.0)
        self.assertEqual(ana_all["source_breakdown"]["Account"]["debits"], 1000.0)
        self.assertEqual(ana_all["source_breakdown"]["Cash"]["debits"], 300.0)
        self.assertEqual(ana_all["source_breakdown"]["Cash"]["credits"], 500.0)

        # Filtered Analytics by source
        ana_cash = self.service.get_analytics_data(source="Cash")
        self.assertEqual(sum(ana_cash["monthly_expenses"]), 300.0)
        self.assertEqual(ana_cash["total_tx_in_range"], 2)

        # Yearly grouping across multiple years
        self.service.add_transaction(Transaction(
            transaction_date="2025-12-15", amount=4000.0, transaction_type="Credit",
            purpose="2025 Bonus", payment_type="Personal", category="Salary & Income", source="Account",
        ))
        self.service.add_transaction(Transaction(
            transaction_date="2025-12-20", amount=750.0, transaction_type="Debit",
            purpose="2025 Dinner", payment_type="Personal", category="Food", source="Cash",
        ))
        ana_yearly = self.service.get_analytics_data(source="All", granularity="yearly")
        self.assertEqual(ana_yearly["granularity"], "yearly")
        self.assertEqual(ana_yearly["months"], ["2025", "2026"])
        self.assertEqual(ana_yearly["monthly_incomes"], [4000.0, 500.0])
        self.assertEqual(ana_yearly["monthly_expenses"], [750.0, 1300.0])

    def test_analytics_detailed_period_category_and_balance_metrics(self):
        """Verify period tx counts, category_details shares/counts, and balance_summary bounds."""
        self.service.update_initial_balance(5000.0)
        self.service.add_transaction(Transaction(
            transaction_date="2026-09-01", amount=2000.0, transaction_type="Credit",
            purpose="Stipend", payment_type="Personal", category="Salary & Income",
        ))
        self.service.add_transaction(Transaction(
            transaction_date="2026-09-05", amount=600.0, transaction_type="Debit",
            purpose="Lunch", payment_type="Personal", category="Food",
        ))
        self.service.add_transaction(Transaction(
            transaction_date="2026-10-02", amount=400.0, transaction_type="Debit",
            purpose="Dinner", payment_type="Personal", category="Food",
        ))
        self.service.add_transaction(Transaction(
            transaction_date="2026-10-10", amount=250.0, transaction_type="Debit",
            purpose="Metro", payment_type="Personal", category="Transport",
        ))

        ana = self.service.get_analytics_data(source="Account")
        self.assertEqual(ana["months"], ["2026-09", "2026-10"])
        self.assertEqual(ana["monthly_credit_counts"], [1, 0])
        self.assertEqual(ana["monthly_debit_counts"], [1, 2])

        cat_details = ana["category_details"]
        self.assertEqual(cat_details[0]["category"], "Food")
        self.assertEqual(cat_details[0]["amount"], 1000.0)
        self.assertEqual(cat_details[0]["count"], 2)
        self.assertAlmostEqual(cat_details[0]["share_pct"], 80.0, places=2)
        self.assertEqual(cat_details[1]["category"], "Transport")
        self.assertEqual(cat_details[1]["count"], 1)
        self.assertAlmostEqual(cat_details[1]["share_pct"], 20.0, places=2)

        bsum = ana["balance_summary"]
        self.assertEqual(bsum["start"], 5000.0)
        self.assertEqual(bsum["max"], 7000.0)
        self.assertEqual(bsum["max_date"], "2026-09-01")
        self.assertEqual(bsum["end"], 5750.0)
        self.assertEqual(bsum["end_date"], "2026-10-10")
        self.assertEqual(bsum["min"], 5750.0)

    def test_filtered_ledger_sort_by_amount(self):
        """Sort by Amount orders transactions High-to-Low / Low-to-High while preserving net balances."""
        self.service.update_initial_balance(5000.0)
        self.service.add_transaction(Transaction(
            transaction_date="2026-10-01", amount=250.0, transaction_type="Debit",
            purpose="Coffee", payment_type="Personal", category="Food",
        ))
        self.service.add_transaction(Transaction(
            transaction_date="2026-10-02", amount=3000.0, transaction_type="Credit",
            purpose="Salary Bonus", payment_type="Personal", category="Salary & Income",
        ))
        self.service.add_transaction(Transaction(
            transaction_date="2026-10-03", amount=950.0, transaction_type="Debit",
            purpose="Groceries", payment_type="Family", category="Groceries",
        ))

        high_to_low = self.service.get_filtered_ledger(sort_order="Sort by Amount (High to Low)")
        self.assertEqual([t.amount for t in high_to_low], [3000.0, 950.0, 250.0])
        # Chronological running balances remain accurate regardless of display sort
        self.assertEqual(high_to_low[0].net_balance, 7750.0)
        self.assertEqual(high_to_low[1].net_balance, 6800.0)
        self.assertEqual(high_to_low[2].net_balance, 4750.0)

        low_to_high = self.service.get_filtered_ledger(sort_order="Sort by Amount (Low to High)")
        self.assertEqual([t.amount for t in low_to_high], [250.0, 950.0, 3000.0])

        # Amount range filtering: min_amount, max_amount, and bounded range
        ranged = self.service.get_filtered_ledger(min_amount=300.0, max_amount=1500.0)
        self.assertEqual([t.amount for t in ranged], [950.0])
        min_only = self.service.get_filtered_ledger(min_amount=950.0)
        self.assertEqual(sorted(t.amount for t in min_only), [950.0, 3000.0])
        max_only = self.service.get_filtered_ledger(max_amount=950.0)
        self.assertEqual(sorted(t.amount for t in max_only), [250.0, 950.0])


if __name__ == "__main__":
    unittest.main()


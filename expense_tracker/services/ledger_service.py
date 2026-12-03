"""
Core business logic: dynamic running balance engine, ledger querying,
filtering, aggregation, and financial metrics.
"""

from collections import defaultdict
from dataclasses import replace
from datetime import datetime, date
from typing import Dict, List, Optional, Tuple, Any

from expense_tracker.config import PAYMENT_SOURCES, PAYMENT_TYPES, SOURCE_ACCOUNT, SOURCE_CASH
from expense_tracker.models.database import DatabaseManager
from expense_tracker.models.transaction import AppSettings, Transaction


class LedgerService:
    """
    Coordinates data retrieval from DatabaseManager and performs dynamic
    running balance calculations, filtering, and statistical aggregations
    across Account and Cash ledgers.
    """

    def __init__(self, db: DatabaseManager):
        self.db = db
        self._cached_version: Optional[int] = None
        self._cached_settings: Optional[AppSettings] = None
        self._account_ledger: List[Transaction] = []
        self._account_balance: float = 0.0
        self._cash_ledger: List[Transaction] = []
        self._cash_balance: float = 0.0
        self._all_ledger: List[Transaction] = []
        self._combined_balance: float = 0.0

    def _invalidate_cache(self) -> None:
        self._cached_version = None

    @staticmethod
    def _apply_running_balances(
        raw_txs: List[Transaction],
        starting_balance: float,
    ) -> Tuple[List[Transaction], float]:
        running_balance = starting_balance
        processed: List[Transaction] = []
        for idx, tx in enumerate(raw_txs, start=1):
            tx.s_no = idx
            tx.previous_balance = round(running_balance, 2)
            if tx.is_credit:
                tx.net_balance = round(running_balance + tx.amount, 2)
            else:
                tx.net_balance = round(running_balance - tx.amount, 2)
            running_balance = tx.net_balance
            processed.append(tx)
        return processed, round(running_balance, 2)

    def _ensure_cache(self) -> Tuple[AppSettings, List[Transaction], float]:
        current_ver = getattr(self.db, "data_version", None)
        if self._cached_version is not None and current_ver is not None and current_ver == self._cached_version:
            return self._cached_settings, self._account_ledger, self._account_balance

        settings = self.db.get_settings()
        all_raw = self.db.get_all_raw_transactions(ascending=True)

        account_raw = [t for t in all_raw if not t.is_cash]
        cash_raw = [t for t in all_raw if t.is_cash]

        account_ledger, account_balance = self._apply_running_balances(account_raw, settings.initial_balance)
        cash_ledger, cash_balance = self._apply_running_balances(cash_raw, settings.cash_initial_balance)

        merged = sorted(
            account_ledger + cash_ledger,
            key=lambda x: (x.transaction_date, x.created_at or "", x.transaction_id or 0),
        )

        self._cached_settings = settings
        self._account_ledger = account_ledger
        self._account_balance = account_balance
        self._cash_ledger = cash_ledger
        self._cash_balance = cash_balance
        self._all_ledger = merged
        self._combined_balance = round(account_balance + cash_balance, 2)
        self._cached_version = current_ver
        return settings, account_ledger, account_balance

    def _get_cached_by_source(self, source: str = SOURCE_ACCOUNT) -> Tuple[AppSettings, List[Transaction], float]:
        settings, account_ledger, account_balance = self._ensure_cache()
        src_norm = (source or SOURCE_ACCOUNT).strip().lower()
        if src_norm == "cash":
            return settings, self._cash_ledger, self._cash_balance
        if src_norm == "all":
            return settings, self._all_ledger, self._combined_balance
        return settings, account_ledger, account_balance

    def get_settings(self) -> AppSettings:
        settings, _, _ = self._ensure_cache()
        return replace(settings)

    def update_initial_balance(self, new_balance: float) -> None:
        self.db.update_initial_balance(new_balance)

    def update_cash_initial_balance(self, new_balance: float) -> None:
        self.db.update_cash_initial_balance(new_balance)

    def update_theme(self, theme: str) -> None:
        self.db.update_theme(theme)

    def get_categories(self) -> List[str]:
        return self.db.get_categories()

    def get_category_records(self) -> List[Dict[str, Any]]:
        return self.db.get_category_records()

    def add_category(self, name: str) -> str:
        return self.db.add_category(name)

    def delete_category(self, name: str) -> bool:
        return self.db.delete_category(name)

    def add_transaction(self, tx: Transaction) -> int:
        if tx.previous_balance is not None:
            existing = self.db.get_all_raw_transactions(source=tx.source)
            if not existing:
                tx_id = self.db.insert_transaction(tx)
                if tx.is_cash:
                    self.db.update_cash_initial_balance(round(float(tx.previous_balance), 2))
                else:
                    self.db.update_initial_balance(round(float(tx.previous_balance), 2))
                return tx_id
        return self.db.insert_transaction(tx)

    def update_transaction(self, tx: Transaction) -> bool:
        return self.db.update_transaction(tx)

    def delete_transaction(self, tx_id: int) -> bool:
        return self.db.delete_transaction(tx_id)

    def delete_transactions_bulk(self, tx_ids: List[int]) -> int:
        return self.db.delete_transactions_bulk(tx_ids)

    def update_transactions_bulk(
        self,
        tx_ids: List[int],
        payment_type: Optional[str] = None,
        category: Optional[str] = None,
    ) -> int:
        return self.db.update_transactions_bulk(
            tx_ids,
            payment_type=payment_type,
            category=category,
        )

    def get_transaction(self, tx_id: int) -> Optional[Transaction]:
        return self.db.get_transaction_by_id(tx_id)

    def calculate_ledger(self, source: str = SOURCE_ACCOUNT) -> Tuple[List[Transaction], float]:
        """
        Dynamically calculates the complete chronological ledger for the given source
        ('Account', 'Cash', or 'All'). Uses a data-version cache so repeated view refreshes
        avoid redundant SQLite reads.
        """
        _, processed, current_balance = self._get_cached_by_source(source)
        return [replace(tx) for tx in processed], current_balance

    def _summarize_transactions(
        self,
        settings: AppSettings,
        txs: List[Transaction],
        initial_balance: float,
        current_net_balance: float,
    ) -> Dict[str, Any]:
        total_credits = 0.0
        total_debits = 0.0
        personal_expenses = 0.0
        family_expenses = 0.0
        grandparents_expenses = 0.0
        personal_credits = 0.0
        family_credits = 0.0
        grandparents_credits = 0.0
        category_totals: Dict[str, float] = defaultdict(float)

        for t in txs:
            amt = t.amount
            if t.is_credit:
                total_credits += amt
                if t.is_personal:
                    personal_credits += amt
                elif t.is_family:
                    family_credits += amt
                elif t.is_grandparents_family:
                    grandparents_credits += amt
            else:
                total_debits += amt
                category_totals[t.category] += amt
                if t.is_personal:
                    personal_expenses += amt
                elif t.is_family:
                    family_expenses += amt
                elif t.is_grandparents_family:
                    grandparents_expenses += amt

        sorted_categories = dict(
            sorted(((k, round(v, 2)) for k, v in category_totals.items()), key=lambda item: item[1], reverse=True)
        )
        top_cat = next(iter(sorted_categories.items()), ("None", 0.0))

        return {
            "initial_balance": round(initial_balance, 2),
            "total_credits": round(total_credits, 2),
            "total_debits": round(total_debits, 2),
            "current_net_balance": round(current_net_balance, 2),
            "total_personal_expenses": round(personal_expenses, 2),
            "total_family_expenses": round(family_expenses, 2),
            "total_grandparents_expenses": round(grandparents_expenses, 2),
            "total_personal_credits": round(personal_credits, 2),
            "total_family_credits": round(family_credits, 2),
            "total_grandparents_credits": round(grandparents_credits, 2),
            "category_expenses": sorted_categories,
            "top_category_name": top_cat[0],
            "top_category_amount": top_cat[1],
            "total_transactions": len(txs),
            "currency": settings.currency,
        }

    def get_dashboard_summary(self, source: str = SOURCE_ACCOUNT) -> Dict[str, Any]:
        """
        Calculates all required dashboard summary figures in a single pass.
        """
        settings, txs, current_net_balance = self._get_cached_by_source(source)
        src_norm = (source or SOURCE_ACCOUNT).strip().lower()
        if src_norm == "cash":
            init_bal = settings.cash_initial_balance
        elif src_norm == "all":
            init_bal = settings.initial_balance + settings.cash_initial_balance
        else:
            init_bal = settings.initial_balance
        return self._summarize_transactions(settings, txs, init_bal, current_net_balance)

    def get_cash_summary(self) -> Dict[str, Any]:
        """Convenience summary specifically for Cash Wallet transactions."""
        return self.get_dashboard_summary(source=SOURCE_CASH)

    def get_available_months(self, source: str = SOURCE_ACCOUNT) -> List[str]:
        """
        Returns list of distinct months present in the ledger in descending order (YYYY-MM).
        Always includes the current month if no transactions exist or current month has no txs.
        """
        _, txs, _ = self._get_cached_by_source(source)
        months = sorted({t.transaction_date[:7] for t in txs if t.transaction_date}, reverse=True)
        current_m = datetime.now().strftime("%Y-%m")
        if not months:
            months = [current_m]
        elif current_m not in months:
            months.insert(0, current_m)
        return months

    def get_available_years(self, source: str = "All") -> List[str]:
        """Returns distinct years (YYYY) in descending order for the given source."""
        _, txs, _ = self._get_cached_by_source(source)
        years = sorted({t.transaction_date[:4] for t in txs if t.transaction_date and len(t.transaction_date) >= 4}, reverse=True)
        current_y = datetime.now().strftime("%Y")
        if not years:
            years = [current_y]
        elif current_y not in years:
            years.insert(0, current_y)
        return years

    def get_monthly_summary(self, month_key: Optional[str] = None) -> Dict[str, Any]:
        """
        Calculates month-specific financial statistics in a single pass.
        """
        settings, txs, _ = self._ensure_cache()
        if not month_key:
            months = sorted({t.transaction_date[:7] for t in txs if t.transaction_date}, reverse=True)
            month_key = months[0] if months else datetime.now().strftime("%Y-%m")

        month_txs = [t for t in txs if t.transaction_date.startswith(month_key)]

        total_credits = 0.0
        credit_count = 0
        total_debits = 0.0
        debit_count = 0
        personal_debits = 0.0
        family_debits = 0.0
        grandparents_debits = 0.0
        personal_credits = 0.0
        family_credits = 0.0
        grandparents_credits = 0.0
        category_totals: Dict[str, float] = defaultdict(float)

        for t in month_txs:
            amt = t.amount
            if t.is_credit:
                total_credits += amt
                credit_count += 1
                if t.is_personal:
                    personal_credits += amt
                elif t.is_family:
                    family_credits += amt
                elif t.is_grandparents_family:
                    grandparents_credits += amt
            else:
                total_debits += amt
                debit_count += 1
                category_totals[t.category] += amt
                if t.is_personal:
                    personal_debits += amt
                elif t.is_family:
                    family_debits += amt
                elif t.is_grandparents_family:
                    grandparents_debits += amt

        net_cash_flow = total_credits - total_debits
        sorted_categories = dict(
            sorted(((k, round(v, 2)) for k, v in category_totals.items()), key=lambda item: item[1], reverse=True)
        )
        top_cat = next(iter(sorted_categories.items()), ("None", 0.0))

        # Opening & closing balance for this month
        if month_txs:
            opening_balance = month_txs[0].previous_balance if month_txs[0].previous_balance is not None else 0.0
            closing_balance = month_txs[-1].net_balance if month_txs[-1].net_balance is not None else 0.0
        else:
            # If no transactions in this month, look at preceding transactions
            prior_txs = [t for t in txs if t.transaction_date < month_key]
            if prior_txs:
                opening_balance = prior_txs[-1].net_balance or 0.0
            else:
                opening_balance = settings.initial_balance
            closing_balance = opening_balance

        try:
            dt = datetime.strptime(month_key, "%Y-%m")
            month_name = dt.strftime("%B %Y")
        except Exception:
            month_name = month_key

        personal_pct = (personal_debits / total_debits * 100) if total_debits > 0 else 0.0
        family_pct = (family_debits / total_debits * 100) if total_debits > 0 else 0.0
        grandparents_pct = (grandparents_debits / total_debits * 100) if total_debits > 0 else 0.0

        return {
            "month_key": month_key,
            "month_name": month_name,
            "total_credits": round(total_credits, 2),
            "credit_count": credit_count,
            "total_debits": round(total_debits, 2),
            "debit_count": debit_count,
            "net_cash_flow": round(net_cash_flow, 2),
            "total_personal_expenses": round(personal_debits, 2),
            "total_family_expenses": round(family_debits, 2),
            "total_grandparents_expenses": round(grandparents_debits, 2),
            "total_personal_credits": round(personal_credits, 2),
            "total_family_credits": round(family_credits, 2),
            "total_grandparents_credits": round(grandparents_credits, 2),
            "category_expenses": sorted_categories,
            "top_category_name": top_cat[0],
            "top_category_amount": top_cat[1],
            "opening_balance": round(opening_balance, 2),
            "closing_balance": round(closing_balance, 2),
            "transaction_count": len(month_txs),
            "personal_pct": round(personal_pct, 1),
            "family_pct": round(family_pct, 1),
            "grandparents_pct": round(grandparents_pct, 1),
            "currency": settings.currency,
        }

    def get_filtered_ledger(
        self,
        search_purpose: str = "",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        tx_type: str = "All",
        payment_type: str = "All",
        category: str = "All",
        sort_order: str = "Date (Newest First)",
        source: str = SOURCE_ACCOUNT,
        min_amount: Optional[float] = None,
        max_amount: Optional[float] = None,
    ) -> List[Transaction]:
        """
        Calculates ledger for specified source ('Account', 'Cash', or 'All'), then applies
        filters and presentation sort while retaining running balance attributes.
        """
        txs, _ = self.calculate_ledger(source=source)

        filtered: List[Transaction] = []
        search_lower = search_purpose.strip().lower()

        for t in txs:
            # Search by purpose
            if search_lower and search_lower not in t.purpose.lower():
                continue

            # Filter by date range
            if start_date and t.transaction_date < start_date:
                continue
            if end_date and t.transaction_date > end_date:
                continue

            # Filter by amount range
            if min_amount is not None and t.amount < min_amount:
                continue
            if max_amount is not None and t.amount > max_amount:
                continue

            # Filter by Credit/Debit
            if tx_type != "All" and t.transaction_type.lower() != tx_type.lower():
                continue

            # Filter by Type of Payment
            if payment_type != "All" and t.payment_type.lower() != payment_type.lower():
                continue

            # Filter by Category
            if category != "All" and t.category.lower() != category.lower():
                continue

            filtered.append(t)

        # Presentation sort
        sort_lower = (sort_order or "").strip().lower()
        if "amount" in sort_lower:
            is_asc = (
                "low to high" in sort_lower
                or "low-to-high" in sort_lower
                or "asc" in sort_lower
                or "smallest" in sort_lower
            ) and "high to low" not in sort_lower
            filtered.sort(
                key=lambda x: (x.amount, x.transaction_date, x.created_at or "", x.transaction_id or 0),
                reverse=not is_asc,
            )
        elif "newest" in sort_lower or "desc" in sort_lower:
            filtered.sort(
                key=lambda x: (x.transaction_date, x.created_at or "", x.transaction_id or 0),
                reverse=True,
            )
        else:
            filtered.sort(
                key=lambda x: (x.transaction_date, x.created_at or "", x.transaction_id or 0),
                reverse=False,
            )

        return filtered

    def get_analytics_data(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        source: str = "All",
        granularity: str = "monthly",
    ) -> Dict[str, Any]:
        """
        Aggregates analytics for charts across Account and Cash (or filtered to one source):
        - Period Income vs Expenses (granularity='monthly' uses YYYY-MM, 'yearly' uses YYYY)
        - Type of Payment Expenses (Personal / Family / Grandparent's Family)
        - Source Breakdown (Account vs Cash credits, debits, counts)
        - Category Expenses (Food, Banking, Entertainment, etc.)
        - Current Balance Trend over time (dates, balances)
        """
        settings, txs, _ = self._get_cached_by_source(source)
        src_norm = (source or "All").strip().lower()
        slice_len = 4 if (granularity or "monthly").strip().lower() == "yearly" else 7

        # Period aggregation and balance trend in a single pass
        monthly_credits = defaultdict(float)
        monthly_debits = defaultdict(float)
        monthly_credit_counts = defaultdict(int)
        monthly_debit_counts = defaultdict(int)
        monthly_account_debits = defaultdict(float)
        monthly_cash_debits = defaultdict(float)
        personal_debits = 0.0
        family_debits = 0.0
        grandparents_debits = 0.0
        category_debits: Dict[str, float] = defaultdict(float)
        category_counts: Dict[str, int] = defaultdict(int)
        balance_trend_points: List[Tuple[str, float]] = []
        active_count = 0
        opening_in_range: Optional[float] = None
        payment_breakdown: Dict[str, Dict[str, Any]] = {
            pt: {"credits": 0.0, "debits": 0.0, "credit_count": 0, "debit_count": 0}
            for pt in PAYMENT_TYPES
        }
        source_breakdown: Dict[str, Dict[str, Any]] = {
            src: {"credits": 0.0, "debits": 0.0, "credit_count": 0, "debit_count": 0}
            for src in PAYMENT_SOURCES
        }

        combined_running = settings.initial_balance + settings.cash_initial_balance
        for t in txs:
            prev_combined = combined_running
            if src_norm == "all":
                combined_running = round(
                    combined_running + t.amount if t.is_credit else combined_running - t.amount,
                    2,
                )

            if start_date and t.transaction_date < start_date:
                continue
            if end_date and t.transaction_date > end_date:
                continue

            if opening_in_range is None:
                opening_in_range = round(
                    prev_combined if src_norm == "all" else (t.previous_balance or 0.0),
                    2,
                )

            active_count += 1
            trend_bal = combined_running if src_norm == "all" else (t.net_balance or 0.0)
            balance_trend_points.append((t.transaction_date, trend_bal))

            month_key = t.transaction_date[:slice_len]  # YYYY-MM or YYYY
            src_key = SOURCE_CASH if t.is_cash else SOURCE_ACCOUNT
            if t.payment_type not in payment_breakdown:
                payment_breakdown[t.payment_type] = {
                    "credits": 0.0,
                    "debits": 0.0,
                    "credit_count": 0,
                    "debit_count": 0,
                }

            if t.is_credit:
                monthly_credits[month_key] += t.amount
                monthly_credit_counts[month_key] += 1
                payment_breakdown[t.payment_type]["credits"] += t.amount
                payment_breakdown[t.payment_type]["credit_count"] += 1
                source_breakdown[src_key]["credits"] += t.amount
                source_breakdown[src_key]["credit_count"] += 1
            elif t.is_debit:
                monthly_debits[month_key] += t.amount
                monthly_debit_counts[month_key] += 1
                if t.is_cash:
                    monthly_cash_debits[month_key] += t.amount
                else:
                    monthly_account_debits[month_key] += t.amount
                payment_breakdown[t.payment_type]["debits"] += t.amount
                payment_breakdown[t.payment_type]["debit_count"] += 1
                source_breakdown[src_key]["debits"] += t.amount
                source_breakdown[src_key]["debit_count"] += 1
                if t.is_personal:
                    personal_debits += t.amount
                elif t.is_family:
                    family_debits += t.amount
                elif t.is_grandparents_family:
                    grandparents_debits += t.amount
                category_debits[t.category] += t.amount
                category_counts[t.category] += 1

        for stats in payment_breakdown.values():
            stats["credits"] = round(stats["credits"], 2)
            stats["debits"] = round(stats["debits"], 2)
            stats["net"] = round(stats["credits"] - stats["debits"], 2)

        for stats in source_breakdown.values():
            stats["credits"] = round(stats["credits"], 2)
            stats["debits"] = round(stats["debits"], 2)
            stats["net"] = round(stats["credits"] - stats["debits"], 2)

        # All months encountered in sorted order
        all_months = sorted(set(monthly_credits.keys()) | set(monthly_debits.keys()))

        income_by_month = [round(monthly_credits[m], 2) for m in all_months]
        expense_by_month = [round(monthly_debits[m], 2) for m in all_months]
        credit_counts_by_month = [monthly_credit_counts[m] for m in all_months]
        debit_counts_by_month = [monthly_debit_counts[m] for m in all_months]
        account_expense_by_month = [round(monthly_account_debits[m], 2) for m in all_months]
        cash_expense_by_month = [round(monthly_cash_debits[m], 2) for m in all_months]

        total_cat_expense = sum(category_debits.values())
        sorted_category_items = sorted(category_debits.items(), key=lambda item: item[1], reverse=True)
        sorted_category_expenses = {k: round(v, 2) for k, v in sorted_category_items}
        category_details = [
            {
                "category": cat,
                "amount": round(amt, 2),
                "count": category_counts[cat],
                "share_pct": round((amt / total_cat_expense * 100.0) if total_cat_expense > 0 else 0.0, 2),
            }
            for cat, amt in sorted_category_items
        ]

        if balance_trend_points:
            min_pt = min(balance_trend_points, key=lambda pt: pt[1])
            max_pt = max(balance_trend_points, key=lambda pt: pt[1])
            balance_summary = {
                "start": opening_in_range if opening_in_range is not None else balance_trend_points[0][1],
                "start_date": balance_trend_points[0][0],
                "end": balance_trend_points[-1][1],
                "end_date": balance_trend_points[-1][0],
                "min": min_pt[1],
                "min_date": min_pt[0],
                "max": max_pt[1],
                "max_date": max_pt[0],
            }
        else:
            fallback_bal = round(
                (settings.initial_balance + settings.cash_initial_balance)
                if src_norm == "all"
                else (settings.cash_initial_balance if src_norm == "cash" else settings.initial_balance),
                2,
            )
            balance_summary = {
                "start": fallback_bal,
                "start_date": "",
                "end": fallback_bal,
                "end_date": "",
                "min": fallback_bal,
                "min_date": "",
                "max": fallback_bal,
                "max_date": "",
            }

        return {
            "months": all_months,
            "monthly_incomes": income_by_month,
            "monthly_expenses": expense_by_month,
            "monthly_credit_counts": credit_counts_by_month,
            "monthly_debit_counts": debit_counts_by_month,
            "monthly_account_expenses": account_expense_by_month,
            "monthly_cash_expenses": cash_expense_by_month,
            "personal_expenses": round(personal_debits, 2),
            "family_expenses": round(family_debits, 2),
            "grandparents_expenses": round(grandparents_debits, 2),
            "payment_type_breakdown": payment_breakdown,
            "source_breakdown": source_breakdown,
            "category_expenses": sorted_category_expenses,
            "category_details": category_details,
            "balance_trend": balance_trend_points,
            "balance_summary": balance_summary,
            "total_tx_in_range": active_count,
            "source_filter": source,
            "granularity": "yearly" if slice_len == 4 else "monthly",
        }


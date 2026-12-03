"""
SQLite Database manager with WAL mode, parameterized queries, and ACID safety.
"""

import os
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Generator, List, Optional, Tuple

from expense_tracker.config import (
    DEFAULT_CASH_INITIAL_BALANCE,
    DEFAULT_CURRENCY,
    DEFAULT_CURRENCY_CODE,
    DEFAULT_INITIAL_BALANCE,
    DEFAULT_PAYMENT_SOURCE,
    PAYMENT_SOURCES,
    PAYMENT_TYPES,
    TRANSACTION_CATEGORIES,
    get_default_database_path,
)
from expense_tracker.models.transaction import AppSettings, Transaction
from expense_tracker.utils.categorizer import infer_category_from_text


class DatabaseManager:
    """
    Manages SQLite database connection, initialization, schema migration,
    CRUD operations, and backups.
    """

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = Path(db_path) if db_path else get_default_database_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.data_version: int = 0
        self.initialize_db()

    def get_connection(self) -> sqlite3.Connection:
        """Create and configure a new SQLite connection."""
        conn = sqlite3.connect(
            str(self.db_path),
            timeout=15.0,
            detect_types=sqlite3.PARSE_DECLTYPES,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA temp_store = MEMORY;")
        return conn

    @contextmanager
    def transaction(self) -> Generator[sqlite3.Cursor, None, None]:
        """Context manager for atomic database transactions."""
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            yield cursor
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize_db(self) -> None:
        """Create tables, indexes, and initial settings if not present."""
        now_iso = datetime.now().isoformat()
        with self.transaction() as cur:
            cur.execute("PRAGMA journal_mode = WAL;")
            # Settings table
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    initial_balance REAL NOT NULL DEFAULT 0.0,
                    cash_initial_balance REAL NOT NULL DEFAULT 0.0,
                    currency TEXT NOT NULL DEFAULT '₹',
                    currency_code TEXT NOT NULL DEFAULT 'INR',
                    theme TEXT NOT NULL DEFAULT 'light',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            cur.execute("PRAGMA table_info(settings);")
            settings_cols = {row["name"] for row in cur.fetchall()}
            if "cash_initial_balance" not in settings_cols:
                cur.execute(
                    "ALTER TABLE settings ADD COLUMN cash_initial_balance REAL NOT NULL DEFAULT 0.0;"
                )

            # Transactions table (create or migrate from legacy schema)
            cur.execute("PRAGMA table_info(transactions);")
            existing_cols = {row["name"] for row in cur.fetchall()}

            if not existing_cols:
                self._create_transactions_table(cur)
            elif "payment_type" not in existing_cols:
                self._migrate_legacy_transactions_table(cur)
            else:
                if "value_date" not in existing_cols:
                    cur.execute("ALTER TABLE transactions ADD COLUMN value_date TEXT DEFAULT NULL;")
                if "reference_number" not in existing_cols:
                    cur.execute("ALTER TABLE transactions ADD COLUMN reference_number TEXT DEFAULT NULL;")
                if "source" not in existing_cols:
                    cur.execute(
                        "ALTER TABLE transactions ADD COLUMN source TEXT NOT NULL DEFAULT 'Account';"
                    )

            # Indexes for stable ordering and query performance
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_tx_date_order
                ON transactions (transaction_date ASC, created_at ASC, transaction_id ASC);
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_tx_payment_type
                ON transactions (payment_type);
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_tx_category
                ON transactions (category);
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_tx_type
                ON transactions (transaction_type);
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_tx_ref_num
                ON transactions (reference_number);
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_tx_source
                ON transactions (source);
                """
            )

            # Seed settings with default ₹10,580 if empty
            cur.execute("SELECT COUNT(*) as count FROM settings WHERE id = 1;")
            row = cur.fetchone()
            if row["count"] == 0:
                cur.execute(
                    """
                    INSERT INTO settings (
                        id, initial_balance, cash_initial_balance, currency, currency_code, theme, created_at, updated_at
                    ) VALUES (1, ?, ?, ?, ?, 'light', ?, ?);
                    """,
                    (
                        DEFAULT_INITIAL_BALANCE,
                        DEFAULT_CASH_INITIAL_BALANCE,
                        DEFAULT_CURRENCY,
                        DEFAULT_CURRENCY_CODE,
                        now_iso,
                        now_iso,
                    ),
                )

            # Categories table (supports built-in defaults + user-added categories)
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS categories (
                    category_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    is_default INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                """
            )
            for cat_name in TRANSACTION_CATEGORIES:
                cur.execute(
                    """
                    INSERT OR IGNORE INTO categories (name, is_default, created_at)
                    VALUES (?, 1, ?);
                    """,
                    (cat_name, now_iso),
                )
            # Ensure any existing transaction categories (e.g. from imports/backups) exist in categories table
            cur.execute(
                """
                INSERT OR IGNORE INTO categories (name, is_default, created_at)
                SELECT DISTINCT TRIM(category), 0, ?
                FROM transactions
                WHERE TRIM(category) != '';
                """,
                (now_iso,),
            )

    @staticmethod
    def _create_transactions_table(cur: sqlite3.Cursor) -> None:
        """Create the current transactions table schema."""
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS transactions (
                transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
                transaction_date TEXT NOT NULL,
                amount REAL NOT NULL CHECK (amount > 0),
                transaction_type TEXT NOT NULL CHECK (transaction_type IN ('Credit', 'Debit')),
                purpose TEXT NOT NULL,
                payment_type TEXT NOT NULL DEFAULT 'Personal'
                    CHECK (payment_type IN ('Personal', 'Family', 'Grandparent''s Family')),
                category TEXT NOT NULL DEFAULT 'Other',
                source TEXT NOT NULL DEFAULT 'Account'
                    CHECK (source IN ('Account', 'Cash')),
                value_date TEXT DEFAULT NULL,
                reference_number TEXT DEFAULT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )

    def _migrate_legacy_transactions_table(self, cur: sqlite3.Cursor) -> None:
        """
        Migrate legacy schema where 'category' held ('Personal', 'Family')
        to 'payment_type' ('Personal', 'Family', "Grandparent's Family") +
        real-life 'category' ('Food', 'Banking', 'Entertainment', etc.).
        """
        cur.execute("DROP INDEX IF EXISTS idx_tx_date_order;")
        cur.execute("DROP INDEX IF EXISTS idx_tx_category;")
        cur.execute("DROP INDEX IF EXISTS idx_tx_type;")
        cur.execute("ALTER TABLE transactions RENAME TO transactions_legacy;")
        self._create_transactions_table(cur)

        cur.execute("SELECT * FROM transactions_legacy;")
        legacy_rows = cur.fetchall()
        for row in legacy_rows:
            legacy_cat = row["category"] if row["category"] in PAYMENT_TYPES else "Personal"
            inferred_cat = infer_category_from_text(row["purpose"], row["transaction_type"])
            cur.execute(
                """
                INSERT INTO transactions (
                    transaction_id, transaction_date, amount, transaction_type,
                    purpose, payment_type, category, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    row["transaction_id"],
                    row["transaction_date"],
                    row["amount"],
                    row["transaction_type"],
                    row["purpose"],
                    legacy_cat,
                    inferred_cat,
                    row["created_at"],
                    row["updated_at"],
                ),
            )

        cur.execute("DROP TABLE transactions_legacy;")

    def get_settings(self) -> AppSettings:
        """Retrieve application settings."""
        with self.transaction() as cur:
            cur.execute("SELECT * FROM settings WHERE id = 1;")
            row = cur.fetchone()
            if row:
                row_keys = row.keys()
                return AppSettings(
                    id=row["id"],
                    initial_balance=float(row["initial_balance"]),
                    cash_initial_balance=float(row["cash_initial_balance"]) if "cash_initial_balance" in row_keys else 0.0,
                    currency=row["currency"],
                    currency_code=row["currency_code"],
                    theme=row["theme"],
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                )
            return AppSettings()

    def update_initial_balance(self, new_balance: float) -> None:
        """Update account initial balance. Running balances will be dynamically recalculated."""
        now_iso = datetime.now().isoformat()
        with self.transaction() as cur:
            cur.execute(
                """
                UPDATE settings
                SET initial_balance = ?, updated_at = ?
                WHERE id = 1;
                """,
                (float(new_balance), now_iso),
            )
        self.data_version += 1

    def update_cash_initial_balance(self, new_balance: float) -> None:
        """Update cash wallet initial balance. Cash running balances will be recalculated."""
        now_iso = datetime.now().isoformat()
        with self.transaction() as cur:
            cur.execute(
                """
                UPDATE settings
                SET cash_initial_balance = ?, updated_at = ?
                WHERE id = 1;
                """,
                (float(new_balance), now_iso),
            )
        self.data_version += 1

    def update_theme(self, theme: str) -> None:
        """Update user UI theme preference ('light' or 'dark')."""
        now_iso = datetime.now().isoformat()
        with self.transaction() as cur:
            cur.execute(
                """
                UPDATE settings
                SET theme = ?, updated_at = ?
                WHERE id = 1;
                """,
                (theme, now_iso),
            )
        self.data_version += 1

    def get_categories(self) -> List[str]:
        """Return all available categories ordered with defaults first and 'Other' last."""
        with self.transaction() as cur:
            cur.execute(
                """
                SELECT name FROM categories
                ORDER BY CASE WHEN LOWER(name) = 'other' THEN 1 ELSE 0 END,
                         is_default DESC,
                         category_id ASC;
                """
            )
            return [row["name"] for row in cur.fetchall()]

    def get_category_records(self) -> List[dict]:
        """Return category metadata including default/custom flag and transaction usage count."""
        with self.transaction() as cur:
            cur.execute(
                """
                SELECT c.name, c.is_default,
                       (SELECT COUNT(*) FROM transactions t WHERE LOWER(t.category) = LOWER(c.name)) AS tx_count
                FROM categories c
                ORDER BY CASE WHEN LOWER(c.name) = 'other' THEN 1 ELSE 0 END,
                         c.is_default DESC,
                         c.category_id ASC;
                """
            )
            return [
                {
                    "name": row["name"],
                    "is_default": bool(row["is_default"]),
                    "tx_count": int(row["tx_count"]),
                }
                for row in cur.fetchall()
            ]

    def add_category(self, name: str) -> str:
        """Add a new custom transaction category. Raises ValueError on invalid or duplicate input."""
        clean_name = " ".join((name or "").strip().split())
        if not clean_name:
            raise ValueError("Category name cannot be empty.")
        if len(clean_name) > 40:
            raise ValueError("Category name must be 40 characters or fewer.")
        if clean_name.lower() == "all":
            raise ValueError("'All' is reserved for filtering.")

        now_iso = datetime.now().isoformat()
        with self.transaction() as cur:
            cur.execute("SELECT name FROM categories WHERE LOWER(name) = LOWER(?);", (clean_name,))
            existing = cur.fetchone()
            if existing:
                raise ValueError(f"Category '{existing['name']}' already exists.")
            cur.execute(
                """
                INSERT INTO categories (name, is_default, created_at)
                VALUES (?, 0, ?);
                """,
                (clean_name, now_iso),
            )
        self.data_version += 1
        return clean_name

    def delete_category(self, name: str) -> bool:
        """Delete a custom category and reassign any matching transactions to 'Other'."""
        clean_name = (name or "").strip()
        if not clean_name:
            raise ValueError("Category name cannot be empty.")

        with self.transaction() as cur:
            cur.execute(
                "SELECT name, is_default FROM categories WHERE LOWER(name) = LOWER(?);",
                (clean_name,),
            )
            row = cur.fetchone()
            if not row:
                return False
            if row["is_default"]:
                raise ValueError(f"Default category '{row['name']}' cannot be deleted.")

            cur.execute(
                "UPDATE transactions SET category = 'Other' WHERE LOWER(category) = LOWER(?);",
                (clean_name,),
            )
            cur.execute("DELETE FROM categories WHERE LOWER(name) = LOWER(?);", (clean_name,))
            deleted = cur.rowcount > 0
        if deleted:
            self.data_version += 1
        return deleted

    @staticmethod
    def _ensure_category_exists(cur: sqlite3.Cursor, category: str) -> None:
        clean_cat = " ".join((category or "").strip().split())
        if clean_cat:
            cur.execute(
                """
                INSERT OR IGNORE INTO categories (name, is_default, created_at)
                VALUES (?, 0, ?);
                """,
                (clean_cat, datetime.now().isoformat()),
            )

    def insert_transaction(self, tx: Transaction) -> int:
        """Insert a new transaction and return generated ID."""
        tx.validate()
        now_iso = datetime.now().isoformat()
        with self.transaction() as cur:
            self._ensure_category_exists(cur, tx.category)
            cur.execute(
                """
                INSERT INTO transactions (
                    transaction_date, amount, transaction_type, purpose,
                    payment_type, category, source, value_date, reference_number,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    tx.transaction_date,
                    round(float(tx.amount), 2),
                    tx.transaction_type,
                    tx.purpose.strip(),
                    tx.payment_type,
                    tx.category.strip(),
                    tx.source or DEFAULT_PAYMENT_SOURCE,
                    (tx.value_date or None),
                    (tx.reference_number.strip() if tx.reference_number else None),
                    tx.created_at or now_iso,
                    now_iso,
                ),
            )
            tx_id = cur.lastrowid
        self.data_version += 1
        return tx_id

    def insert_transactions_bulk(self, transactions: List[Transaction]) -> int:
        """Atomically insert multiple transactions in a single SQLite transaction."""
        if not transactions:
            return 0
        for tx in transactions:
            tx.validate()

        now_iso = datetime.now().isoformat()
        unique_categories = {
            " ".join((tx.category or "").strip().split())
            for tx in transactions
            if tx.category and tx.category.strip()
        }
        rows = [
            (
                tx.transaction_date,
                round(float(tx.amount), 2),
                tx.transaction_type,
                tx.purpose.strip(),
                tx.payment_type,
                tx.category.strip(),
                tx.source or DEFAULT_PAYMENT_SOURCE,
                (tx.value_date or None),
                (tx.reference_number.strip() if tx.reference_number else None),
                tx.created_at or now_iso,
                now_iso,
            )
            for tx in transactions
        ]

        with self.transaction() as cur:
            if unique_categories:
                cur.executemany(
                    """
                    INSERT OR IGNORE INTO categories (name, is_default, created_at)
                    VALUES (?, 0, ?);
                    """,
                    [(cat, now_iso) for cat in unique_categories],
                )
            cur.executemany(
                """
                INSERT INTO transactions (
                    transaction_date, amount, transaction_type, purpose,
                    payment_type, category, source, value_date, reference_number,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                rows,
            )
        self.data_version += 1
        return len(rows)

    def update_transaction(self, tx: Transaction) -> bool:
        """Update an existing transaction."""
        if not tx.transaction_id:
            raise ValueError("Cannot update transaction without transaction_id.")
        tx.validate()
        now_iso = datetime.now().isoformat()
        with self.transaction() as cur:
            self._ensure_category_exists(cur, tx.category)
            cur.execute(
                """
                UPDATE transactions
                SET transaction_date = ?,
                    amount = ?,
                    transaction_type = ?,
                    purpose = ?,
                    payment_type = ?,
                    category = ?,
                    source = ?,
                    value_date = ?,
                    reference_number = ?,
                    updated_at = ?
                WHERE transaction_id = ?;
                """,
                (
                    tx.transaction_date,
                    round(float(tx.amount), 2),
                    tx.transaction_type,
                    tx.purpose.strip(),
                    tx.payment_type,
                    tx.category.strip(),
                    tx.source or DEFAULT_PAYMENT_SOURCE,
                    (tx.value_date or None),
                    (tx.reference_number.strip() if tx.reference_number else None),
                    now_iso,
                    tx.transaction_id,
                ),
            )
            updated = cur.rowcount > 0
        if updated:
            self.data_version += 1
        return updated

    def delete_transaction(self, transaction_id: int) -> bool:
        """Delete a transaction by ID."""
        with self.transaction() as cur:
            cur.execute("DELETE FROM transactions WHERE transaction_id = ?;", (transaction_id,))
            deleted = cur.rowcount > 0
        if deleted:
            self.data_version += 1
        return deleted

    def delete_transactions_bulk(self, transaction_ids: List[int]) -> int:
        """Atomically delete multiple transactions by ID and return deleted count."""
        clean_ids = sorted({int(tid) for tid in transaction_ids if tid is not None})
        if not clean_ids:
            return 0
        placeholders = ", ".join("?" for _ in clean_ids)
        with self.transaction() as cur:
            cur.execute(
                f"DELETE FROM transactions WHERE transaction_id IN ({placeholders});",
                clean_ids,
            )
            count = cur.rowcount
        if count:
            self.data_version += 1
        return count

    def update_transactions_bulk(
        self,
        transaction_ids: List[int],
        payment_type: Optional[str] = None,
        category: Optional[str] = None,
    ) -> int:
        """
        Atomically update payment_type and/or category for multiple transactions.
        Returns the number of rows updated.
        """
        clean_ids = sorted({int(tid) for tid in transaction_ids if tid is not None})
        if not clean_ids:
            return 0

        updates: List[str] = []
        params: List[object] = []

        if payment_type is not None:
            if payment_type not in PAYMENT_TYPES:
                raise ValueError(
                    f"Invalid type of payment: '{payment_type}'. "
                    f"Expected one of {', '.join(PAYMENT_TYPES)}."
                )
            updates.append("payment_type = ?")
            params.append(payment_type)

        if category is not None:
            clean_cat = " ".join(category.strip().split())
            if not clean_cat:
                raise ValueError("Category cannot be empty.")
            updates.append("category = ?")
            params.append(clean_cat)

        if not updates:
            return 0

        now_iso = datetime.now().isoformat()
        updates.append("updated_at = ?")
        params.append(now_iso)

        placeholders = ", ".join("?" for _ in clean_ids)
        params.extend(clean_ids)

        with self.transaction() as cur:
            if category is not None:
                self._ensure_category_exists(cur, category)
            cur.execute(
                f"UPDATE transactions SET {', '.join(updates)} WHERE transaction_id IN ({placeholders});",
                params,
            )
            updated = cur.rowcount
        if updated:
            self.data_version += 1
        return updated

    def get_transaction_by_id(self, transaction_id: int) -> Optional[Transaction]:
        """Fetch a single transaction by ID."""
        with self.transaction() as cur:
            cur.execute("SELECT * FROM transactions WHERE transaction_id = ?;", (transaction_id,))
            row = cur.fetchone()
            if row:
                return Transaction.from_row(dict(row))
            return None

    def get_all_raw_transactions(
        self,
        ascending: bool = True,
        source: Optional[str] = None,
    ) -> List[Transaction]:
        """
        Fetch transactions ordered canonically:
        ORDER BY transaction_date ASC/DESC, created_at ASC/DESC, transaction_id ASC/DESC.
        Optionally filter by source ('Account' or 'Cash').
        """
        order = "ASC" if ascending else "DESC"
        where_clause = ""
        params: Tuple[object, ...] = ()
        if source in PAYMENT_SOURCES:
            where_clause = "WHERE source = ?"
            params = (source,)

        with self.transaction() as cur:
            cur.execute(
                f"""
                SELECT transaction_id, transaction_date, amount, transaction_type,
                       purpose, payment_type, category, source, value_date,
                       reference_number, created_at, updated_at
                FROM transactions
                {where_clause}
                ORDER BY transaction_date {order}, created_at {order}, transaction_id {order};
                """,
                params,
            )
            return [
                Transaction(
                    transaction_id=r[0],
                    transaction_date=r[1],
                    amount=float(r[2]),
                    transaction_type=r[3],
                    purpose=r[4],
                    payment_type=r[5] or "Personal",
                    category=r[6] or "Other",
                    source=r[7] or DEFAULT_PAYMENT_SOURCE,
                    value_date=r[8],
                    reference_number=r[9],
                    created_at=r[10],
                    updated_at=r[11],
                )
                for r in cur.fetchall()
            ]

    def backup_database(self, dest_path: Path) -> None:
        """
        Online backup of the SQLite database to destination path.
        Uses SQLite's native backup API for consistency even while active.
        """
        dest_path = Path(dest_path)
        dest_path.parent.mkdir(parents=True, exist_ok=True)

        source_conn = self.get_connection()
        try:
            dest_conn = sqlite3.connect(str(dest_path))
            try:
                source_conn.backup(dest_conn)
            finally:
                dest_conn.close()
        finally:
            source_conn.close()

    def restore_database(self, src_path: Path) -> None:
        """
        Restore database from a backup file.
        Validates structure before replacing, creating a safety recovery file.
        """
        src_path = Path(src_path)
        if not src_path.is_file():
            raise FileNotFoundError(f"Backup file not found: {src_path}")

        # Validate that the backup contains expected tables
        test_conn = sqlite3.connect(str(src_path))
        try:
            cur = test_conn.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
            tables = {row[0] for row in cur.fetchall()}
            if "transactions" not in tables or "settings" not in tables:
                raise ValueError("The selected file is not a valid Expense Tracker database backup.")
        finally:
            test_conn.close()

        # Create temporary pre-restore backup
        safety_backup = self.db_path.with_suffix(".db.bak")
        try:
            self.backup_database(safety_backup)
        except Exception:
            pass

        # Perform restore using native backup API
        source_backup_conn = sqlite3.connect(str(src_path))
        target_conn = self.get_connection()
        try:
            source_backup_conn.backup(target_conn)
        finally:
            source_backup_conn.close()
            target_conn.close()

        # Ensure restored older backups are migrated to the latest schema
        self.initialize_db()
        self.data_version += 1


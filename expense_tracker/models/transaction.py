"""
Data model and representation for transactions and settings.
"""

from dataclasses import dataclass
from datetime import datetime, date
from typing import Optional, Dict, Any

from expense_tracker.config import (
    DEFAULT_CATEGORY,
    DEFAULT_PAYMENT_SOURCE,
    DEFAULT_PAYMENT_TYPE,
    PAYMENT_SOURCES,
    PAYMENT_TYPES,
)


@dataclass
class Transaction:
    """
    Represents an expense tracker transaction.
    """
    transaction_id: Optional[int] = None
    transaction_date: str = ""  # Format: YYYY-MM-DD
    amount: float = 0.0
    transaction_type: str = "Debit"  # "Credit" or "Debit"
    purpose: str = ""
    payment_type: str = DEFAULT_PAYMENT_TYPE  # "Personal", "Family", or "Grandparent's Family"
    category: str = DEFAULT_CATEGORY  # Real-life category: "Food", "Banking", "Entertainment", etc.
    source: str = DEFAULT_PAYMENT_SOURCE  # "Account" or "Cash"
    value_date: Optional[str] = None  # Format: YYYY-MM-DD (if distinct from Transaction Date)
    reference_number: Optional[str] = None  # Unique bank transaction / UTR / cheque reference
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    # Dynamically calculated ledger fields (not stored in DB as raw values to avoid stale states)
    s_no: Optional[int] = None
    previous_balance: Optional[float] = None
    net_balance: Optional[float] = None

    @property
    def is_credit(self) -> bool:
        return self.transaction_type.lower() == "credit"

    @property
    def is_debit(self) -> bool:
        return self.transaction_type.lower() == "debit"

    @property
    def is_personal(self) -> bool:
        return self.payment_type.lower() == "personal"

    @property
    def is_family(self) -> bool:
        return self.payment_type.lower() == "family"

    @property
    def is_grandparents_family(self) -> bool:
        return self.payment_type.lower() == "grandparent's family"

    @property
    def is_cash(self) -> bool:
        return (self.source or DEFAULT_PAYMENT_SOURCE).lower() == "cash"

    @property
    def is_account(self) -> bool:
        return not self.is_cash

    def validate(self) -> None:
        """Validate transaction fields before persisting."""
        if not self.transaction_date:
            raise ValueError("Transaction date is required.")
        # Validate date format
        try:
            datetime.strptime(self.transaction_date, "%Y-%m-%d")
        except ValueError:
            raise ValueError("Invalid date format. Expected YYYY-MM-DD.")

        if self.amount is None or self.amount <= 0:
            raise ValueError("Amount must be greater than zero.")

        if round(self.amount, 2) <= 0:
            raise ValueError("Amount must be at least ₹0.01.")

        if self.transaction_type not in ("Credit", "Debit"):
            raise ValueError(f"Invalid transaction type: '{self.transaction_type}'. Expected 'Credit' or 'Debit'.")

        if not self.purpose or not self.purpose.strip():
            raise ValueError("Purpose/Description cannot be empty.")

        if self.payment_type not in PAYMENT_TYPES:
            raise ValueError(
                f"Invalid type of payment: '{self.payment_type}'. "
                f"Expected one of {', '.join(PAYMENT_TYPES)}."
            )

        if not self.category or not self.category.strip():
            raise ValueError("Category cannot be empty.")

        if self.source not in PAYMENT_SOURCES:
            raise ValueError(
                f"Invalid transaction source: '{self.source}'. "
                f"Expected one of {', '.join(PAYMENT_SOURCES)}."
            )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "transaction_id": self.transaction_id,
            "transaction_date": self.transaction_date,
            "amount": self.amount,
            "transaction_type": self.transaction_type,
            "purpose": self.purpose,
            "payment_type": self.payment_type,
            "category": self.category,
            "source": self.source,
            "value_date": self.value_date,
            "reference_number": self.reference_number,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "s_no": self.s_no,
            "previous_balance": self.previous_balance,
            "net_balance": self.net_balance,
        }

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "Transaction":
        return cls(
            transaction_id=row["transaction_id"],
            transaction_date=row["transaction_date"],
            amount=float(row["amount"]),
            transaction_type=row["transaction_type"],
            purpose=row["purpose"],
            payment_type=row.get("payment_type") or DEFAULT_PAYMENT_TYPE,
            category=row.get("category") or DEFAULT_CATEGORY,
            source=row.get("source") or DEFAULT_PAYMENT_SOURCE,
            value_date=row.get("value_date"),
            reference_number=row.get("reference_number"),
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )


@dataclass
class AppSettings:
    """
    Application settings persisted in the database.
    """
    id: int = 1
    initial_balance: float = 10580.0
    cash_initial_balance: float = 0.0
    currency: str = "₹"
    currency_code: str = "INR"
    theme: str = "light"  # "light" or "dark"
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


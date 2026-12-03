"""
Shared keyword-based categorization helper for mapping transaction descriptions
to Payment Type (Personal / Family / Grandparent's Family) and real-life Category
(Food, Banking, Entertainment, Groceries, etc.).
"""

import re
from typing import Tuple

from expense_tracker.config import DEFAULT_CATEGORY, DEFAULT_PAYMENT_TYPE

# Keyword -> (payment_type, category, clean_tag)
KEYWORD_RULES = {
    # Food & Dining
    "food": ("Personal", "Food", "Food"),
    "swiggy": ("Personal", "Food", "Food"),
    "zomato": ("Personal", "Food", "Food"),
    "restaurant": ("Personal", "Food", "Food"),
    "cafe": ("Personal", "Food", "Food"),
    "coffee": ("Personal", "Food", "Food"),
    "dining": ("Personal", "Food", "Food"),
    "bakery": ("Personal", "Food", "Food"),
    "mcdonald": ("Personal", "Food", "Food"),
    "kfc": ("Personal", "Food", "Food"),
    "burger": ("Personal", "Food", "Food"),
    "pizza": ("Personal", "Food", "Food"),
    "tiffin": ("Personal", "Food", "Food"),
    "tiffins": ("Personal", "Food", "Food"),
    "snacks": ("Personal", "Food", "Food"),
    "golden han": ("Family", "Food", "Food"),
    "melting ca": ("Personal", "Food", "Food"),
    # Groceries
    "blinkit": ("Family", "Groceries", "Groceries"),
    "zepto": ("Family", "Groceries", "Groceries"),
    "instamart": ("Family", "Groceries", "Groceries"),
    "grocery": ("Family", "Groceries", "Groceries"),
    "groceries": ("Family", "Groceries", "Groceries"),
    "supermarket": ("Family", "Groceries", "Groceries"),
    "dmart": ("Family", "Groceries", "Groceries"),
    "avenue sup": ("Family", "Groceries", "Groceries"),
    "bigbasket": ("Family", "Groceries", "Groceries"),
    "milk": ("Family", "Groceries", "Groceries"),
    "vegetable": ("Family", "Groceries", "Groceries"),
    "fruits": ("Family", "Groceries", "Groceries"),
    # Entertainment & Subscriptions
    "netflix": ("Personal", "Entertainment", "Entertainment"),
    "bookmyshow": ("Personal", "Entertainment", "Entertainment"),
    "pvr": ("Personal", "Entertainment", "Entertainment"),
    "inox": ("Personal", "Entertainment", "Entertainment"),
    "movie": ("Personal", "Entertainment", "Entertainment"),
    "cinema": ("Personal", "Entertainment", "Entertainment"),
    "entertainment": ("Personal", "Entertainment", "Entertainment"),
    "hotstar": ("Personal", "Entertainment", "Entertainment"),
    "prime video": ("Personal", "Entertainment", "Entertainment"),
    "gaming": ("Personal", "Entertainment", "Entertainment"),
    "steam": ("Personal", "Entertainment", "Entertainment"),
    "spotify": ("Personal", "Subscriptions", "Subscriptions"),
    "openai": ("Personal", "Subscriptions", "Subscriptions"),
    "subscription": ("Personal", "Subscriptions", "Subscriptions"),
    "youtube": ("Personal", "Subscriptions", "Subscriptions"),
    # Banking & Transfers
    "banking": ("Personal", "Banking", "Banking"),
    "bank": ("Personal", "Banking", "Banking"),
    "atm": ("Personal", "Banking", "Banking"),
    "interest": ("Personal", "Banking", "Bank Interest"),
    "dividend": ("Personal", "Banking", "Dividend"),
    "emi": ("Personal", "Banking", "Banking"),
    "loan": ("Personal", "Banking", "Banking"),
    "neft": ("Personal", "Banking", "Banking"),
    "imps": ("Personal", "Banking", "Banking"),
    "rtgs": ("Personal", "Banking", "Banking"),
    "deposit": ("Personal", "Banking", "Banking"),
    "credit deposit": ("Family", "Banking", "Banking"),
    "upi": ("Personal", "Transfers", "Transfers"),
    "transfer": ("Personal", "Transfers", "Transfers"),
    # Utilities
    "electricity": ("Family", "Utilities", "Utilities"),
    "water bill": ("Family", "Utilities", "Utilities"),
    "gas bill": ("Family", "Utilities", "Utilities"),
    "broadband": ("Family", "Utilities", "Utilities"),
    "wifi": ("Family", "Utilities", "Utilities"),
    "airtel": ("Family", "Utilities", "Utilities"),
    "jio": ("Family", "Utilities", "Utilities"),
    "recharge": ("Personal", "Utilities", "Utilities"),
    "utilities": ("Family", "Utilities", "Utilities"),
    # Salary & Income
    "salary": ("Personal", "Salary & Income", "Salary"),
    "payroll": ("Personal", "Salary & Income", "Salary"),
    "bonus": ("Personal", "Salary & Income", "Bonus"),
    "freelance": ("Personal", "Salary & Income", "Freelance"),
    "consulting": ("Personal", "Salary & Income", "Consulting"),
    # Housing & Rent
    "rent": ("Family", "Housing & Rent", "Rent"),
    "maintenance": ("Family", "Housing & Rent", "Housing & Rent"),
    # Shopping
    "amazon": ("Personal", "Shopping", "Shopping"),
    "flipkart": ("Personal", "Shopping", "Shopping"),
    "myntra": ("Personal", "Shopping", "Shopping"),
    "shopping": ("Personal", "Shopping", "Shopping"),
    "stationery": ("Family", "Shopping", "Shopping"),
    "statio": ("Family", "Shopping", "Shopping"),
    # Healthcare
    "hospital": ("Family", "Healthcare", "Healthcare"),
    "pharmacy": ("Family", "Healthcare", "Healthcare"),
    "apollo": ("Family", "Healthcare", "Healthcare"),
    "medical": ("Family", "Healthcare", "Healthcare"),
    "medicine": ("Family", "Healthcare", "Healthcare"),
    "medicines": ("Family", "Healthcare", "Healthcare"),
    "doctor": ("Family", "Healthcare", "Healthcare"),
    "healthcare": ("Family", "Healthcare", "Healthcare"),
    # Education
    "school": ("Family", "Education", "Education"),
    "tuition": ("Family", "Education", "Education"),
    "college": ("Personal", "Education", "Education"),
    "education": ("Personal", "Education", "Education"),
    # Transport & Fuel
    "petrol": ("Personal", "Transport", "Fuel"),
    "fuel": ("Personal", "Transport", "Fuel"),
    "pump": ("Personal", "Transport", "Fuel"),
    "uber": ("Personal", "Transport", "Cab / Transport"),
    "ola": ("Personal", "Transport", "Cab / Transport"),
    "metro": ("Personal", "Transport", "Transport"),
    "transport": ("Personal", "Transport", "Transport"),
    # Grandparent's Family keywords
    "grandparent": ("Grandparent's Family", "Other", "Grandparent's Family"),
    "grandparents": ("Grandparent's Family", "Other", "Grandparent's Family"),
    "grandpa": ("Grandparent's Family", "Other", "Grandparent's Family"),
    "grandma": ("Grandparent's Family", "Other", "Grandparent's Family"),
}

# Pre-compile regex patterns once at import time for fast transaction classification
_COMPILED_KEYWORD_RULES = tuple(
    (re.compile(r"\b" + re.escape(kw) + r"\b"), pay_type, category, clean_tag)
    for kw, (pay_type, category, clean_tag) in KEYWORD_RULES.items()
)


def infer_category_from_text(description: str, transaction_type: str = "Debit") -> str:
    """Infer real-life Category (Food, Banking, Entertainment, etc.) from description."""
    desc_lower = (description or "").lower()
    for pattern, _pay_type, category, _tag in _COMPILED_KEYWORD_RULES:
        if pattern.search(desc_lower):
            return category
    if transaction_type == "Credit":
        return "Banking"
    return DEFAULT_CATEGORY


def infer_payment_and_category(
    description: str,
    default_type: str = "Debit",
    default_payment_type: str = DEFAULT_PAYMENT_TYPE,
) -> Tuple[str, str, str, str]:
    """
    Infer (payment_type, category, clean_purpose, transaction_type) from description.
    """
    desc_lower = (description or "").lower()

    if any(k in desc_lower for k in ("salary", "payroll", "dividend", "interest credit", "refund", "cashback")):
        inferred_type = "Credit"
    else:
        inferred_type = default_type

    inferred_payment_type = default_payment_type
    inferred_category = DEFAULT_CATEGORY
    desc_clean = (description or "").strip()
    inferred_purpose = desc_clean

    for pattern, pay_type, cat, clean_tag in _COMPILED_KEYWORD_RULES:
        if pattern.search(desc_lower):
            inferred_payment_type = pay_type
            inferred_category = cat
            if clean_tag.lower() in desc_lower:
                inferred_purpose = desc_clean
            else:
                inferred_purpose = f"{clean_tag} ({desc_clean})"
            break

    if inferred_category == DEFAULT_CATEGORY and inferred_type == "Credit":
        inferred_category = "Banking"

    return inferred_payment_type, inferred_category, inferred_purpose, inferred_type


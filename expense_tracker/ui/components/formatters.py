"""
Indian Rupee (INR) currency and date formatting utilities.
"""

from datetime import date, datetime
from typing import Union


def format_inr_number(amount: Union[int, float], decimals: int = 2) -> str:
    """
    Format a number in Indian numbering system:
    e.g.,
        10580.00   -> "10,580.00"
        100000.00  -> "1,00,000.00"
        1234567.89 -> "12,34,567.89"
    """
    if amount is None:
        amount = 0.0

    is_negative = amount < 0
    abs_amount = abs(amount)

    if decimals > 0:
        formatted_dec = f"{abs_amount:.{decimals}f}"
        int_part, dec_part = formatted_dec.split(".")
    else:
        int_part = str(int(round(abs_amount)))
        dec_part = ""

    # Apply Indian grouping to int_part:
    # Rightmost 3 digits, then groups of 2 digits
    if len(int_part) <= 3:
        grouped_int = int_part
    else:
        last3 = int_part[-3:]
        rest = int_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        groups.append(last3)
        grouped_int = ",".join(groups)

    result = f"{grouped_int}.{dec_part}" if dec_part else grouped_int
    return f"-{result}" if is_negative else result


def format_currency(
    amount: Union[int, float],
    symbol: str = "₹",
    decimals: int = 2,
    include_sign_space: bool = False,
) -> str:
    """
    Format amount as Indian Rupee string, e.g. '₹10,580.00' or '-₹500.00'
    """
    if amount is None:
        amount = 0.0

    is_negative = amount < 0
    formatted_num = format_inr_number(abs(amount), decimals=decimals)

    if is_negative:
        return f"-{symbol}{formatted_num}"
    return f"{symbol}{formatted_num}"


def parse_currency_input(text: str) -> float:
    """
    Parse a string entered by user into float.
    Removes currency symbols, commas, spaces.
    Raises ValueError on invalid numeric string.
    """
    cleaned = (
        text.replace("₹", "")
        .replace("Rs.", "")
        .replace("Rs", "")
        .replace(",", "")
        .strip()
    )
    if not cleaned:
        raise ValueError("Amount cannot be empty")
    val = float(cleaned)
    if val < 0:
        raise ValueError("Amount cannot be negative")
    return round(val, 2)


def format_display_date(dt_str: str) -> str:
    """
    Convert YYYY-MM-DD or ISO datetime to readable 'DD MMM YYYY'.
    e.g. '2026-11-11' -> '11 Nov 2026'
    """
    if not dt_str:
        return ""
    try:
        # Check if contains time
        if "T" in dt_str:
            d = datetime.fromisoformat(dt_str).date()
        elif " " in dt_str:
            d = datetime.strptime(dt_str.split(" ")[0], "%Y-%m-%d").date()
        else:
            d = datetime.strptime(dt_str, "%Y-%m-%d").date()
        return d.strftime("%d %b %Y")
    except Exception:
        return dt_str


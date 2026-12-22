"""Input validation and parsing utilities for MediStock AI APIs."""

import re
from datetime import date, datetime
from bson import ObjectId

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

VALID_CATEGORIES = [
    "Antibiotics",
    "Analgesics",
    "Cardiovascular",
    "Diabetes",
    "Respiratory",
    "Vitamins & Supplements",
    "Gastrointestinal",
    "First Aid",
    "Vaccines",
    "Other",
]

VALID_UNITS = [
    "Tablets",
    "Capsules",
    "Bottles",
    "Vials",
    "Syrups",
    "Strips",
    "Boxes",
    "Inhalers",
    "Tubes",
    "Packs",
]


def clean_str(value, max_len: int = 200) -> str:
    """Safely trim and bound a string field."""
    if value is None:
        return ""
    return str(value).strip()[:max_len]


def is_valid_email(email: str) -> bool:
    return bool(EMAIL_REGEX.match(email or ""))


def is_valid_object_id(value: str) -> bool:
    return bool(value and ObjectId.is_valid(value))


def parse_non_negative_int(value, field_name: str) -> tuple[int | None, str | None]:
    try:
        num = int(value)
    except (TypeError, ValueError):
        return None, f"{field_name} must be a whole number."
    if num < 0:
        return None, f"{field_name} cannot be negative."
    return num, None


def parse_positive_int(value, field_name: str) -> tuple[int | None, str | None]:
    try:
        num = int(value)
    except (TypeError, ValueError):
        return None, f"{field_name} must be a whole number."
    if num <= 0:
        return None, f"{field_name} must be greater than zero."
    return num, None


def parse_non_negative_float(value, field_name: str) -> tuple[float | None, str | None]:
    try:
        num = round(float(value), 2)
    except (TypeError, ValueError):
        return None, f"{field_name} must be a valid number."
    if num < 0:
        return None, f"{field_name} cannot be negative."
    return num, None


def parse_iso_date(value: str, field_name: str) -> tuple[str | None, str | None]:
    raw = clean_str(value, 30)
    if not raw:
        return None, f"{field_name} is required."
    try:
        parsed = datetime.strptime(raw, "%Y-%m-%d").date()
        return parsed.isoformat(), None
    except ValueError:
        return None, f"{field_name} must use YYYY-MM-DD format."


def compute_days_until(iso_date_str: str) -> int | None:
    """Return number of days from today until the given ISO date string."""
    if not iso_date_str:
        return None
    try:
        target = datetime.strptime(iso_date_str, "%Y-%m-%d").date()
        return (target - date.today()).days
    except ValueError:
        return None


def compute_medicine_status(quantity: int, reorder_level: int, expiry_date: str) -> dict:
    """Compute stock & expiry status flags for a medicine document."""
    days_to_expiry = compute_days_until(expiry_date)
    is_expired = days_to_expiry is not None and days_to_expiry < 0
    is_expiring_soon = days_to_expiry is not None and 0 <= days_to_expiry <= 30
    is_out_of_stock = quantity == 0
    is_low_stock = 0 < quantity <= reorder_level

    if is_expired:
        status = "Expired"
    elif is_out_of_stock:
        status = "Out of Stock"
    elif is_low_stock:
        status = "Low Stock"
    elif is_expiring_soon:
        status = "Expiring Soon"
    else:
        status = "In Stock"

    return {
        "status": status,
        "days_to_expiry": days_to_expiry,
        "is_expired": is_expired,
        "is_expiring_soon": is_expiring_soon,
        "is_out_of_stock": is_out_of_stock,
        "is_low_stock": is_low_stock,
    }

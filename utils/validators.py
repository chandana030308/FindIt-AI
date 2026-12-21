"""
utils/validators.py - Input checks shared by the report pages.

Every check_...() function returns None when the value is fine, or a short
error message (a string) when it is not.
"""

import re
from datetime import date

EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$")
PHONE_ALLOWED_PATTERN = re.compile(r"^\+?[0-9\s\-()]+$")

MIN_PHONE_DIGITS = 7
MAX_PHONE_DIGITS = 15


def check_text(value, label, min_length=2, max_length=200):
    """Required text with a minimum and maximum length."""
    value = (value or "").strip()
    if not value:
        return f"{label} is required."
    if len(value) < min_length:
        return f"{label} must be at least {min_length} characters long."
    if len(value) > max_length:
        return f"{label} must be at most {max_length} characters long."
    return None


def check_choice(value, label, allowed):
    """The value must be one of the allowed options (e.g. a category)."""
    if not value:
        return f"Please select the {label.lower()}."
    if value not in allowed:
        return f"{label} is not valid."
    return None


def check_email(email, label="Contact email"):
    email = (email or "").strip()
    if not email:
        return f"{label} is required."
    if len(email) > 255 or not EMAIL_PATTERN.match(email):
        return f"Please enter a valid {label.lower()} (for example name@example.com)."
    return None


def check_phone(phone, label="Contact phone number"):
    """Accepts digits, spaces, dashes, brackets and an optional leading +."""
    phone = (phone or "").strip()
    if not phone:
        return f"{label} is required."
    digits = re.sub(r"\D", "", phone)
    if (
        len(phone) > 30
        or not PHONE_ALLOWED_PATTERN.match(phone)
        or not MIN_PHONE_DIGITS <= len(digits) <= MAX_PHONE_DIGITS
    ):
        return (f"Please enter a valid {label.lower()} "
                f"({MIN_PHONE_DIGITS} to {MAX_PHONE_DIGITS} digits, for example +91 98765 43210).")
    return None


def check_date_not_future(value, label):
    if not isinstance(value, date):
        return f"Please select the {label.lower()}."
    if value > date.today():
        return f"{label} cannot be in the future."
    return None
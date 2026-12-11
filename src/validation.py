import re
from datetime import date, datetime, timedelta

MAX_BOOKING_DAYS = 60
TIME_PATTERN = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_id(value, field_name="id"):
    if isinstance(value, bool) or value is None:
        raise ValueError(f"{field_name} must be a positive integer.")

    if isinstance(value, int):
        parsed = value
    elif isinstance(value, str):
        cleaned = value.strip()
        if not cleaned.isdigit():
            raise ValueError(f"{field_name} must be a positive integer.")
        parsed = int(cleaned)
    else:
        raise ValueError(f"{field_name} must be a positive integer.")

    if parsed <= 0:
        raise ValueError(f"{field_name} must be a positive integer.")

    return parsed


def validate_date(date_str, reference_date=None):
    if not isinstance(date_str, str) or not date_str.strip():
        raise ValueError("Date must be provided in YYYY-MM-DD format.")

    cleaned = date_str.strip()
    try:
        parsed_date = datetime.strptime(cleaned, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError("Invalid date format; use YYYY-MM-DD.") from exc

    today = reference_date if reference_date is not None else date.today()
    max_date = today + timedelta(days=MAX_BOOKING_DAYS)

    if parsed_date < today:
        raise ValueError("Date cannot be in the past.")

    if parsed_date > max_date:
        raise ValueError(f"Date cannot be more than {MAX_BOOKING_DAYS} days in the future.")

    return parsed_date.isoformat()


def validate_time(time_str):
    if not isinstance(time_str, str) or not time_str.strip():
        raise ValueError("Time must be provided in HH:MM format.")

    cleaned = time_str.strip()
    if not TIME_PATTERN.match(cleaned):
        raise ValueError("Invalid time format; use HH:MM (00:00 to 23:59).")

    return cleaned


def validate_email(email_str):
    if not isinstance(email_str, str) or not email_str.strip():
        raise ValueError("Email address is required.")

    cleaned = email_str.strip()
    if not EMAIL_PATTERN.match(cleaned):
        raise ValueError("Invalid email address format.")

    return cleaned


def validate_phone(phone_str):
    if not isinstance(phone_str, str) or not phone_str.strip():
        raise ValueError("Phone number is required.")

    cleaned = phone_str.strip()
    if not cleaned.isdigit() or not (10 <= len(cleaned) <= 11):
        raise ValueError("Phone number must contain 10 or 11 digits only.")

    return cleaned
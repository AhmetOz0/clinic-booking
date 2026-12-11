from datetime import date, timedelta
import pytest

from src.validation import (
    validate_date,
    validate_email,
    validate_id,
    validate_phone,
    validate_time,
)


def test_validate_id_valid():
    assert validate_id(5) == 5
    assert validate_id("12") == 12
    assert validate_id("  3  ") == 3


@pytest.mark.parametrize("bad_value", [0, -1, "0", "-5", "abc", "", None, True, False, 1.5])
def test_validate_id_invalid(bad_value):
    with pytest.raises(ValueError):
        validate_id(bad_value)


def test_validate_date_valid_boundaries():
    ref = date(2026, 12, 11)
    assert validate_date("2026-12-11", reference_date=ref) == "2026-12-11"
    boundary = (ref + timedelta(days=60)).isoformat()
    assert validate_date(boundary, reference_date=ref) == boundary


@pytest.mark.parametrize(
    "bad_date",
    ["2026-12-10", "2027-02-10", "2026-02-30", "11-12-2026", "not-a-date", ""],
)
def test_validate_date_invalid(bad_date):
    ref = date(2026, 12, 11)
    with pytest.raises(ValueError):
        validate_date(bad_date, reference_date=ref)


@pytest.mark.parametrize("valid_time", ["00:00", "09:30", "14:15", "23:59"])
def test_validate_time_valid(valid_time):
    assert validate_time(valid_time) == valid_time


@pytest.mark.parametrize("bad_time", ["9:30", "24:00", "12:60", "ab:cd", "12:30:00", ""])
def test_validate_time_invalid(bad_time):
    with pytest.raises(ValueError):
        validate_time(bad_time)


@pytest.mark.parametrize("valid_email", ["test@example.com", "user.name+tag@clinic.org"])
def test_validate_email_valid(valid_email):
    assert validate_email(valid_email) == valid_email.strip()


@pytest.mark.parametrize("bad_email", ["invalid", "user@", "@domain.com", "user@domain", ""])
def test_validate_email_invalid(bad_email):
    with pytest.raises(ValueError):
        validate_email(bad_email)


@pytest.mark.parametrize("valid_phone", ["5551234567", "05551234567"])
def test_validate_phone_valid(valid_phone):
    assert validate_phone(valid_phone) == valid_phone


@pytest.mark.parametrize("bad_phone", ["123456789", "123456789012", "0555-123-4567", "+905551234567", ""])
def test_validate_phone_invalid(bad_phone):
    with pytest.raises(ValueError):
        validate_phone(bad_phone)
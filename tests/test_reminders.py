import datetime

import pytest

from booking import book, cancel
from db import get_connection
from reminders import inbox, notify_promoted, schedule_reminder, send_due
from seed import seed

TODAY = datetime.date.today()
MONDAY = str(TODAY + datetime.timedelta(days=7 - TODAY.weekday()))
SUNDAY_BEFORE = str(TODAY + datetime.timedelta(days=6 - TODAY.weekday()))
BEFORE = "2000-01-01 00:00"
AFTER = "2999-01-01 00:00"


@pytest.fixture
def conn(tmp_path):
    path = str(tmp_path / "test.db")
    seed(path)
    connection = get_connection(path)
    yield connection
    connection.close()


def booked_with_reminder(conn):
    appointment_id = book(conn, 1, 1, MONDAY, "10:00")
    schedule_reminder(conn, appointment_id)
    return appointment_id


def sent_values(conn):
    return [r["sent"] for r in conn.execute("SELECT sent FROM reminders")]


def test_reminder_is_one_day_before(conn):
    booked_with_reminder(conn)
    row = conn.execute("SELECT send_at FROM reminders").fetchone()
    assert row["send_at"] == f"{SUNDAY_BEFORE} 10:00"


def test_send_due_only_sends_when_time_has_come(conn):
    booked_with_reminder(conn)
    send_due(conn, BEFORE)
    assert sent_values(conn) == [0]
    send_due(conn, AFTER)
    assert sent_values(conn) == [1]


def test_cancelled_appointment_is_not_reminded(conn):
    cancel(conn, booked_with_reminder(conn))
    send_due(conn, AFTER)
    assert sent_values(conn) == [0]


def test_inbox_shows_only_own_messages(conn):
    notify_promoted(conn, book(conn, 1, 1, MONDAY, "10:00"))
    assert "waiting list" in inbox(conn, 1)[0]["message"]
    assert inbox(conn, 2) == []
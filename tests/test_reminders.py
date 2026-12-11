import datetime

import pytest

from booking import book, cancel, change, free_slots, join_waiting_list
from db import get_connection
from reminders import inbox, send_due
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
    return book(conn, 1, 1, MONDAY, "10:00")


def full_day_with_one_waiting(conn):
    ids = [book(conn, 1, i + 1, MONDAY, t) for i, t in enumerate(free_slots(conn, 1, MONDAY))]
    join_waiting_list(conn, 1, 10, MONDAY)
    return ids[0]


def waiting_list_messages(conn, patient_id):
    return [r for r in inbox(conn, patient_id) if "waiting list" in r["message"]]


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
    booked_with_reminder(conn)
    send_due(conn, AFTER)
    assert len(inbox(conn, 1)) == 1
    assert inbox(conn, 2) == []


def test_promoted_patient_is_notified_after_cancel(conn):
    cancel(conn, full_day_with_one_waiting(conn))
    assert len(waiting_list_messages(conn, 10)) == 1


def test_promoted_patient_is_notified_after_change(conn):
    first = full_day_with_one_waiting(conn)
    wednesday = str(TODAY + datetime.timedelta(days=9 - TODAY.weekday()))
    change(conn, first, wednesday, "09:00")
    assert len(waiting_list_messages(conn, 10)) == 1

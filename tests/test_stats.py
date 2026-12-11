import datetime

import pytest

from booking import book, cancel
from db import get_connection
from seed import seed
from stats import (
    appointments_per_doctor,
    appointments_per_weekday,
    bar_chart,
    cancellation_rate,
    count_slots,
    occupancy_rate,
)

TODAY = datetime.date.today()
MONDAY = str(TODAY + datetime.timedelta(days=7 - TODAY.weekday()))
SUNDAY = str(TODAY + datetime.timedelta(days=13 - TODAY.weekday()))
SELIN = "Dr. Selin Arslan"


@pytest.fixture
def conn(tmp_path):
    path = str(tmp_path / "test.db")
    seed(path)
    connection = get_connection(path)
    yield connection
    connection.close()


@pytest.fixture
def one_booked_one_cancelled(conn):
    book(conn, 1, 1, MONDAY, "10:00")
    cancel(conn, book(conn, 1, 2, MONDAY, "10:30"))
    return conn


def test_counts_ignore_cancelled(one_booked_one_cancelled):
    assert appointments_per_doctor(one_booked_one_cancelled).to_dict() == {SELIN: 1}
    assert appointments_per_weekday(one_booked_one_cancelled).to_dict() == {0: 1}


def test_cancellation_rate(one_booked_one_cancelled):
    assert cancellation_rate(one_booked_one_cancelled) == 50


def test_cancellation_rate_without_appointments(conn):
    assert cancellation_rate(conn) == 0


def test_occupancy_rate(one_booked_one_cancelled):
    assert count_slots(one_booked_one_cancelled, 1, MONDAY, SUNDAY) == 20
    rates = occupancy_rate(one_booked_one_cancelled, MONDAY, SUNDAY)
    assert rates[SELIN] == 5
    assert rates["Dr. Murat Kaplan"] == 0


def test_bar_chart_works_without_data(conn):
    assert bar_chart(appointments_per_doctor(conn), "empty")

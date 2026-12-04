"""Tests for src/booking.py. Run from the project folder:  pytest"""

# =============================================================================
# test_booking.py — RANDEVU KURALLARININ TESTLERİ
#
# Her "test_..." fonksiyonu bir kuralı kontrol eder. pytest hepsini bulur,
# çalıştırır ve geçen/kalanları raporlar.
#   assert X                      → X doğru olmalı, değilse test KALIR
#   with pytest.raises(ValueError) → içindeki satır HATA vermeli (reddetmeli)
# =============================================================================

import datetime

import pytest

from booking import book, cancel, change, free_slots, join_waiting_list, make_slots
from db import get_connection
from seed import seed

# Testler her gün çalışsın diye tarihleri bugüne göre hesaplıyoruz.
TODAY = datetime.date.today()
MONDAY = str(TODAY + datetime.timedelta(days=7 - TODAY.weekday()))   # gelecek pazartesi
WEDNESDAY = str(TODAY + datetime.timedelta(days=9 - TODAY.weekday()))  # ondan 2 gün sonra
SATURDAY = str(TODAY + datetime.timedelta(days=12 - TODAY.weekday()))
PAST_MONDAY = "2020-01-06"

# Dr. Selin (id=1): Pazartesi ve Çarşamba 09:00-12:00, 30 dk
SELIN = 1


@pytest.fixture
def conn(tmp_path):
    """Her test için YENİ, geçici bir veritabanı (asıl clinic.db'ye dokunmaz)."""
    path = str(tmp_path / "test.db")
    seed(path)
    connection = get_connection(path)
    yield connection          # testi çalıştır
    connection.close()        # test bitince kapat


# --- saat listesi ------------------------------------------------------------

def test_make_slots():
    assert make_slots("09:00", "12:00", 30) == ["09:00", "09:30", "10:00", "10:30", "11:00", "11:30"]
    assert make_slots("13:00", "17:00", 45) == ["13:00", "13:45", "14:30", "15:15", "16:00"]


# --- boş saatler -------------------------------------------------------------

def test_free_slots_on_working_day(conn):
    assert len(free_slots(conn, SELIN, MONDAY)) == 6


def test_free_slots_on_day_off(conn):
    assert free_slots(conn, SELIN, SATURDAY) == []


# --- randevu almak -----------------------------------------------------------

def test_book_removes_slot(conn):
    book(conn, SELIN, 1, MONDAY, "10:00")
    assert "10:00" not in free_slots(conn, SELIN, MONDAY)


def test_double_booking_rejected(conn):
    book(conn, SELIN, 1, MONDAY, "10:00")
    with pytest.raises(ValueError):
        book(conn, SELIN, 2, MONDAY, "10:00")      # aynı saat, başka hasta


def test_patient_cannot_be_in_two_places(conn):
    book(conn, SELIN, 1, MONDAY, "10:00")
    with pytest.raises(ValueError):
        book(conn, 3, 1, MONDAY, "10:00")          # aynı hasta, aynı saat, başka doktor


def test_past_date_rejected(conn):
    with pytest.raises(ValueError):
        book(conn, SELIN, 1, PAST_MONDAY, "10:00")


def test_time_outside_schedule_rejected(conn):
    with pytest.raises(ValueError):
        book(conn, SELIN, 1, MONDAY, "09:10")


# --- iptal ve değiştirme -----------------------------------------------------

def test_cancel_frees_slot(conn):
    appt = book(conn, SELIN, 1, MONDAY, "10:00")
    cancel(conn, appt)
    assert "10:00" in free_slots(conn, SELIN, MONDAY)
    with pytest.raises(ValueError):
        cancel(conn, appt)                          # iki kez iptal edilemez


def test_change_moves_appointment(conn):
    appt = book(conn, SELIN, 1, MONDAY, "10:00")
    change(conn, appt, WEDNESDAY, "11:00")
    assert "10:00" in free_slots(conn, SELIN, MONDAY)
    assert "11:00" not in free_slots(conn, SELIN, WEDNESDAY)


def test_failed_change_keeps_old_appointment(conn):
    appt = book(conn, SELIN, 1, MONDAY, "10:00")
    with pytest.raises(ValueError):
        change(conn, appt, WEDNESDAY, "09:10")      # geçersiz saat
    assert "10:00" not in free_slots(conn, SELIN, MONDAY)   # eski randevu hâlâ duruyor


# --- bekleme listesi ---------------------------------------------------------

def fill_day(conn):
    """Dr. Selin'in pazartesisini hastalar 1..6 ile doldur; ilk randevunun id'sini döndür."""
    ids = [book(conn, SELIN, i + 1, MONDAY, t) for i, t in enumerate(free_slots(conn, SELIN, MONDAY))]
    return ids[0]


def test_waiting_list_only_when_day_full(conn):
    with pytest.raises(ValueError):
        join_waiting_list(conn, SELIN, 10, MONDAY)  # boş saat var → sıraya girilmez


def test_waiting_list_no_duplicates(conn):
    fill_day(conn)
    join_waiting_list(conn, SELIN, 10, MONDAY)
    with pytest.raises(ValueError):
        join_waiting_list(conn, SELIN, 10, MONDAY)


def test_cancel_gives_slot_to_waiting_patient(conn):
    first = fill_day(conn)                          # 09:00 hasta 1'de
    join_waiting_list(conn, SELIN, 10, MONDAY)
    new_id = cancel(conn, first)
    row = conn.execute("SELECT patient_id, time FROM appointments WHERE id = ?", (new_id,)).fetchone()
    assert row["patient_id"] == 10 and row["time"] == "09:00"
    assert conn.execute("SELECT count(*) FROM waiting_list").fetchone()[0] == 0

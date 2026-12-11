"""Tests for app.py (the shared base pages). Run from the project folder:  pytest"""

# Flask'ın "test client"ı: tarayıcı açmadan sayfaları çağırır.
#   client.get("/")              → ana sayfayı aç
#   client.post("/choose", ...)  → formu gönder

import datetime

import pytest

from app import app
from db import get_connection
from seed import seed


@pytest.fixture
def client(tmp_path):
    """Her test için geçici veritabanı + test client."""
    path = str(tmp_path / "test.db")
    seed(path)
    app.config["DB_PATH"] = path
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


def test_home_lists_people(client):
    page = client.get("/").get_data(as_text=True)
    assert "Who are you?" in page
    assert "Dr. Selin Arslan" in page


def test_choose_patient_goes_to_patient_page(client):
    response = client.post("/choose", data={"role": "patient", "person_id": "1"})
    assert response.headers["Location"].endswith("/patient")
    with client.session_transaction() as s:
        assert s["role"] == "patient" and s["user_id"] == 1


@pytest.mark.parametrize("form", [
    {"role": "admin", "person_id": "1"},      # bilinmeyen rol
    {"role": "patient", "person_id": "abc"},  # sayı değil
    {"role": "doctor", "person_id": "999"},   # böyle doktor yok
    {},                                       # boş form
])
def test_choose_rejects_bad_input(client, form):
    response = client.post("/choose", data=form)
    assert response.headers["Location"].endswith("/")
    with client.session_transaction() as s:
        assert "user_id" not in s


def test_logout_clears_session(client):
    client.post("/choose", data={"role": "patient", "person_id": "1"})
    response = client.get("/logout")
    assert response.headers["Location"].endswith("/")
    with client.session_transaction() as s:
        assert "user_id" not in s


def test_patient_home_renders_without_build_error(client):
    client.post("/choose", data={"role": "patient", "person_id": "1"})
    response = client.get("/patient")
    assert response.status_code == 200


def test_patient_inbox_renders(client):
    client.post("/choose", data={"role": "patient", "person_id": "1"})
    response = client.get("/patient/inbox")
    assert response.status_code == 200


def test_patient_inbox_shows_due_reminder(client):
    future_date = (datetime.date.today() + datetime.timedelta(days=2)).isoformat()
    conn = get_connection(app.config["DB_PATH"])
    appt_id = conn.execute(
        "INSERT INTO appointments (doctor_id, patient_id, date, time) VALUES (1, 1, ?, '09:00')",
        (future_date,),
    ).lastrowid
    # Gönderme zamanı geçmişte → sayfa açılınca "gönderilmiş" olmalı.
    conn.execute(
        "INSERT INTO reminders (appointment_id, send_at, message) VALUES (?, '2000-01-01 00:00', 'Test reminder')",
        (appt_id,),
    )
    conn.commit()
    conn.close()

    client.post("/choose", data={"role": "patient", "person_id": "1"})
    assert "Test reminder" in client.get("/patient/inbox").get_data(as_text=True)


@pytest.mark.parametrize("role, links", [
    ("patient", ["My Appointments", "Inbox", "Log out"]),
    ("doctor", ["Working Hours", "Statistics", "Log out"]),
])
def test_menu_matches_role(client, role, links):
    client.post("/choose", data={"role": role, "person_id": "1"})
    page = client.get("/" + role).get_data(as_text=True)
    for link in links:
        assert link in page


def test_doctor_hours_rejects_empty_slot_minutes(client):
    client.post("/choose", data={"role": "doctor", "person_id": "1"})
    response = client.post(
        "/doctor/hours",
        data={"weekday": "0", "start_time": "09:00", "end_time": "12:00", "slot_minutes": ""},
        follow_redirects=True,
    )
    assert "Slot minutes must be a number" in response.get_data(as_text=True)


def test_patient_cannot_cancel_another_patients_appointment(client):
    future_date = (datetime.date.today() + datetime.timedelta(days=2)).isoformat()
    conn = get_connection(app.config["DB_PATH"])
    conn.execute(
        "INSERT INTO appointments (doctor_id, patient_id, date, time, status) VALUES (?, ?, ?, ?, 'booked')",
        (1, 1, future_date, "09:00"),
    )
    conn.commit()
    appt_id = conn.execute("SELECT id FROM appointments WHERE patient_id = 1").fetchone()["id"]
    conn.close()

    client.post("/choose", data={"role": "patient", "person_id": "2"})
    client.post(
        "/patient/appointments",
        data={"action": "cancel", "appointment_id": str(appt_id)},
        follow_redirects=True,
    )

    conn = get_connection(app.config["DB_PATH"])
    status = conn.execute("SELECT status FROM appointments WHERE id = ?", (appt_id,)).fetchone()["status"]
    conn.close()
    assert status == "booked"
"""Tests for app.py (the shared base pages). Run from the project folder:  pytest"""

# Flask'ın "test client"ı: tarayıcı açmadan sayfaları çağırır.
#   client.get("/")              → ana sayfayı aç
#   client.post("/choose", ...)  → formu gönder

import pytest

from app import app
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

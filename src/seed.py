
"""Fill the database with synthetic (made-up) data."""

# =============================================================================
# seed.py — SAHTE VERİ ÜRETİCİ
#
# Veritabanını SİLER, tabloları yeniden kurar ve sahte doktor, hasta ve
# çalışma saatleriyle doldurur. Herkes bu dosyayı çalıştırınca aynı veriye sahip olur.
# Çalıştırmak için (proje klasöründe):  python src/seed.py
#
# Bütün isimler uydurmadır; e-postalar "example.com" (örnek kullanım için
# ayrılmış, kimseye ait olmayan alan adı) kullanır. Gerçek kişi verisi yoktur.
# =============================================================================

import os
import random

from db import DB_PATH, get_connection, init_db

# Aynı "rastgele" sonuçları her seferinde almak için (tekrarlanabilirlik).
random.seed(42)

# --- VERİLER -----------------------------------------------------------------

# (isim, uzmanlık) — listedeki sıraya göre id alırlar: ilk doktor id=1, ikinci id=2 ...
DOCTORS = [
    ("Dr. Selin Arslan", "Cardiology"),
    ("Dr. Murat Kaplan", "Dermatology"),
    ("Dr. Zeynep Tuna", "Pediatrics"),
    ("Dr. Kerem Yalin", "Orthopedics"),
    ("Dr. Defne Ozer", "Neurology"),
]

# Hastaların adları bu iki listeden rastgele birleştirilecek.
FIRST_NAMES = ["Ali", "Elif", "Can", "Zeynep", "Mehmet", "Selin", "Burak",
               "Deniz", "Emre", "Ece", "Kerem", "Merve", "Omer", "Derya"]
LAST_NAMES = ["Kaya", "Demir", "Arslan", "Kurt", "Polat",
              "Aksoy", "Erdem", "Tekin", "Bulut", "Kara"]

# (doctor_id, weekday, start_time, end_time, slot_minutes)
# weekday: 0 = Pazartesi, 1 = Salı, 2 = Çarşamba, 3 = Perşembe, 4 = Cuma
SCHEDULES = [
    (1, 0, "09:00", "12:00", 30),
    (1, 2, "09:00", "12:00", 30),
    (1, 4, "13:00", "17:00", 30),
    (2, 1, "10:00", "16:00", 20),
    (2, 3, "10:00", "16:00", 20),
    (3, 0, "09:00", "15:00", 15),
    (3, 1, "09:00", "15:00", 15),
    (3, 2, "09:00", "15:00", 15),
    (4, 3, "08:30", "12:30", 30),
    (4, 4, "08:30", "12:30", 30),
    (5, 0, "13:00", "17:00", 45),
    (5, 2, "13:00", "17:00", 45),
]


# --- FONKSİYONLAR ------------------------------------------------------------

def make_patients(count):
    """Return a list of `count` made-up patients as (name, email, phone) tuples."""
    patients = []

    for i in range(count):
        first = random.choice(FIRST_NAMES)
        last = random.choice(LAST_NAMES)

        name = first + " " + last
        email = f"{first}.{last}{i}@example.com".lower()
        phone = "05" + str(random.randint(100000000, 999999999))

        patients.append((name, email, phone))

    return patients


def seed(path=DB_PATH):
    """Delete the old database and fill a new one with synthetic data."""
    # Eski veritabanı varsa sil → her seferinde temiz başlangıç.
    if os.path.exists(path):
        os.remove(path)
    init_db(path)

    conn = get_connection(path)

    # Doktorları ekle. executemany: listedeki HER tuple için bu INSERT'i bir kez çalıştırır.executemany() birden fazla kaydı tek bir SQL komutuyla sırayla eklemek için kullanılır.
    # ? işaretleri tuple'daki değerlerle sırayla doldurulur (SQL injection'a karşı güvenli).
    conn.executemany("INSERT INTO doctors (name, specialty) VALUES (?, ?)", DOCTORS)

    patients = make_patients(20)
    conn.executemany(
        "INSERT INTO patients (name, email, phone) VALUES (?, ?, ?)",
        patients
    )

    conn.executemany(
        "INSERT INTO schedules (doctor_id, weekday, start_time, end_time, slot_minutes) VALUES (?, ?, ?, ?, ?)",
        SCHEDULES
    )

    conn.commit()

    conn.close()
    print(f"Seeded {path}: {len(DOCTORS)} doctors, 20 patients, {len(SCHEDULES)} schedule rows")


if __name__ == "__main__":
    seed()

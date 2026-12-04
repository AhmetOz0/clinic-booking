"""Database module: opens the SQLite connection and creates the tables."""

# =============================================================================
# db.py — VERİTABANI DOSYASI
#
# Bu dosyanın sadece 2 görevi var:
#   1) clinic.db adlı veritabanı dosyasında tabloları ("çekmeceleri") kurmak
#   2) Diğer dosyalara veritabanı bağlantısı ("anahtar") vermek
#
# Randevu alma, iptal etme gibi işler burada DEĞİL, booking.py'de olacak.
# Çalıştırmak için (proje klasöründe):  python src/db.py
# =============================================================================

# Python'la birlikte gelen SQLite modülü. Ayrıca kurmaya gerek yok.
import sqlite3

# Veritabanı dosyasının adı. Bir değişkende tutuyoruz ki adı değiştirmek
# istersek sadece burayı değiştirelim. BÜYÜK HARF = "bu değer sabit" demek.
DB_PATH = "clinic.db"


# -----------------------------------------------------------------------------
# TABLOLARIN TARİFİ (SQL)
# Aşağıdaki üç tırnaklı metin Python değil, SQL. Python bu metni sadece bir
# değişkende tutuyor; init_db() fonksiyonu onu veritabanına gönderiyor.
#
# SQL kelimeleri:
#   CREATE TABLE IF NOT EXISTS → tablo yoksa oluştur, varsa dokunma
#   INTEGER / TEXT             → sayı / metin
#   PRIMARY KEY                → her satırın benzersiz numarası (1, 2, 3... otomatik)
#   NOT NULL                   → bu alan boş bırakılamaz
#   REFERENCES tablo(id)       → bu değer o tabloda var olan bir id olmalı (foreign key)
#   CHECK (...)                → değer bu koşulu sağlamalı, yoksa kayıt reddedilir
#   UNIQUE (...)               → bu sütunların birleşimi tabloda tekrar edemez
#   --                         → SQL'de yorum satırı (Python'daki # gibi)
# -----------------------------------------------------------------------------
SCHEMA = """
-- DOKTORLAR: her satır bir doktor. Örnek: (1, 'Dr. Kaya', 'Cardiology')
CREATE TABLE IF NOT EXISTS doctors (
    id        INTEGER PRIMARY KEY,
    name      TEXT NOT NULL,
    specialty TEXT NOT NULL
);

-- HASTALAR: her satır bir hasta. Veriler sahte (sentetik), gerçek kişi yok.
CREATE TABLE IF NOT EXISTS patients (
    id    INTEGER PRIMARY KEY,
    name  TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT NOT NULL
);

-- ÇALIŞMA SAATLERİ: her satır = bir doktorun haftanın bir günündeki çalışması.
-- Örnek: (doktor 1, Pazartesi, '09:00'-'12:00', 30 dk) → 09:00, 09:30, ... 11:30 slotları
CREATE TABLE IF NOT EXISTS schedules (
    id           INTEGER PRIMARY KEY,
    doctor_id    INTEGER NOT NULL REFERENCES doctors(id),             -- var olan bir doktor olmalı
    weekday      INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6),    -- 0 = Pazartesi ... 6 = Pazar
    start_time   TEXT    NOT NULL,                                     -- 'HH:MM' biçiminde, ör. '09:00'
    end_time     TEXT    NOT NULL,
    slot_minutes INTEGER NOT NULL CHECK (slot_minutes BETWEEN 10 AND 120),  -- bir randevu kaç dakika
    CHECK (start_time < end_time),   -- başlangıç bitişten önce olmalı ('12:00'-'09:00' olmaz)
    UNIQUE (doctor_id, weekday)      -- bir doktorun aynı gün için tek satırı olabilir
);

-- RANDEVULAR: her satır = bir hastanın bir doktordan aldığı bir randevu.
-- İptal edilen randevu SİLİNMEZ, status'u 'cancelled' olur (geçmiş + istatistik için).
CREATE TABLE IF NOT EXISTS appointments (
    id         INTEGER PRIMARY KEY,
    doctor_id  INTEGER NOT NULL REFERENCES doctors(id),
    patient_id INTEGER NOT NULL REFERENCES patients(id),
    date       TEXT    NOT NULL,                       -- 'YYYY-MM-DD', ör. '2026-12-15'
    time       TEXT    NOT NULL,                       -- 'HH:MM',      ör. '10:30'
    status     TEXT    NOT NULL DEFAULT 'booked'       -- değer verilmezse 'booked' olur
               CHECK (status IN ('booked', 'cancelled')),
    created_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))  -- kayıt anı (bilgisayarın yerel saati)
);

-- ÇİFT RANDEVU ENGELİ (projenin en önemli kuralı):
-- Aynı doktor + aynı tarih + aynı saat için yalnızca BİR aktif ('booked') randevu olabilir.
-- "WHERE status = 'booked'" sayesinde iptal edilmiş randevular sayılmaz → boşalan saat tekrar alınabilir.
CREATE UNIQUE INDEX IF NOT EXISTS one_booking_per_doctor_slot
    ON appointments (doctor_id, date, time) WHERE status = 'booked';

-- Aynı mantık hasta için: bir hasta aynı anda iki farklı doktorda olamaz.
CREATE UNIQUE INDEX IF NOT EXISTS one_booking_per_patient_slot
    ON appointments (patient_id, date, time) WHERE status = 'booked';

-- BEKLEME LİSTESİ: "Bu doktorun bu günü dolu, yer açılırsa bana verin."
-- Saat (time) YOK: hasta o günün herhangi bir saatini bekliyor.
-- Sıra: ilk yazılan ilk alır (created_at / id küçük olan önce).
CREATE TABLE IF NOT EXISTS waiting_list (
    id         INTEGER PRIMARY KEY,
    doctor_id  INTEGER NOT NULL REFERENCES doctors(id),
    patient_id INTEGER NOT NULL REFERENCES patients(id),
    date       TEXT    NOT NULL,                                   -- 'YYYY-MM-DD'
    created_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (doctor_id, patient_id, date)   -- aynı hasta aynı gün için iki kez sıraya giremez
);

-- HATIRLATMALAR (simüle e-posta): gerçek e-posta GÖNDERİLMEZ.
-- Mesaj burada saklanır; zamanı gelince "gönderildi" işaretlenir ve
-- hastanın uygulama içindeki gelen kutusunda görünür.
-- Her mesaj bir randevuya bağlı (hasta ve doktor bilgisi randevudan bulunur).
CREATE TABLE IF NOT EXISTS reminders (
    id             INTEGER PRIMARY KEY,
    appointment_id INTEGER NOT NULL REFERENCES appointments(id),
    send_at        TEXT    NOT NULL,                     -- 'YYYY-MM-DD HH:MM', ne zaman gönderilecek
    message        TEXT    NOT NULL,                     -- mesajın metni
    sent           INTEGER NOT NULL DEFAULT 0
                   CHECK (sent IN (0, 1))                -- 0 = bekliyor, 1 = gönderildi
);
"""


def get_connection(path=DB_PATH):
    """Open the database and return a connection."""
    # Veritabanı dosyasını aç (yoksa oluşturur). conn = bağlantı = "anahtar".
    conn = sqlite3.connect(path)

    # SQLite, REFERENCES (foreign key) kuralını varsayılan olarak KONTROL ETMEZ.
    # Bu satır olmasa, var olmayan 999 numaralı doktora kayıt yazılabilirdi.
    conn.execute("PRAGMA foreign_keys = ON")

    # Sorgu sonuçlarına sütun adıyla erişmek için: row["name"]  (yoksa row[1] yazardık)
    conn.row_factory = sqlite3.Row

    return conn


def init_db(path=DB_PATH):
    """Create all tables (safe to run many times)."""
    conn = get_connection(path)   # 1) veritabanını aç
    conn.executescript(SCHEMA)    # 2) yukarıdaki SQL tarifini çalıştır → tablolar oluşur
    conn.close()                  # 3) bağlantıyı kapat


# Bu blok SADECE dosya doğrudan çalıştırılınca (python src/db.py) çalışır.
# Başka bir dosya "import db" derse çalışmaz.
if __name__ == "__main__":
    init_db()
    print("Database ready:", DB_PATH)

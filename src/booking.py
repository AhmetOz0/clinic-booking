"""Booking rules: free slots, booking, cancelling, waiting list."""

# =============================================================================
# booking.py — RANDEVU KURALLARI
#
# Projenin "beyni". Web sayfaları (app.py) buradaki fonksiyonları çağıracak.
# Bu dosya HTML bilmez; sadece veritabanı ve kurallarla ilgilenir.
# =============================================================================

import datetime


# --- 1. ADIM: SAAT LİSTESİ ---------------------------------------------------

def to_minutes(hhmm):
    """'09:30' -> 570  (gece yarısından beri geçen dakika)"""

    parts = hhmm.split(":")
    hour = int(parts[0])
    minute = int(parts[1])

    return hour * 60 + minute


def to_hhmm(minutes):
    """570 -> '09:30'"""
    hour = minutes // 60
    minute = minutes % 60
    return f"{hour:02d}:{minute:02d}"


def make_slots(start_time, end_time, slot_minutes):
    """('09:00', '12:00', 30) -> ['09:00', '09:30', ..., '11:30']"""
    slots = []
    start = to_minutes(start_time)   # '09:00' -> 540
    end = to_minutes(end_time)       # '12:00' -> 720

    t = start
    while t + slot_minutes <= end:   # randevu mesai bitmeden SIĞIYOR mu?
        slots.append(to_hhmm(t))     # 540 -> '09:00' olarak listeye ekle
        t = t + slot_minutes         # bir sonraki saate geç
    return slots


# --- 2. ADIM: BOŞ SAATLER ----------------------------------------------------

def free_slots(conn, doctor_id, date):
    """Return the free 'HH:MM' times of a doctor on a date ('YYYY-MM-DD')."""
    # 1) Tarih haftanın hangi günü? '2026-12-14' -> 0 (Pazartesi)
    weekday = datetime.date.fromisoformat(date).weekday()

    # 2) Doktorun o günkü çalışma satırı. fetchone(): ilk satır, yoksa None.
    row = conn.execute(
        "SELECT start_time, end_time, slot_minutes FROM schedules WHERE doctor_id = ? AND weekday = ?",
        (doctor_id, weekday),
    ).fetchone()

    # Satır yoksa doktor o gün çalışmıyor → boş liste.
    if row is None:
        return []

    # 3) O günün bütün saatleri: 09:00, 09:30 ... 11:30
    all_slots = make_slots(row["start_time"], row["end_time"], row["slot_minutes"])

    # Dolu saatler: o doktorun o tarihteki AKTİF ('booked') randevuları.
    rows = conn.execute(
        "SELECT time FROM appointments WHERE doctor_id = ? AND date = ? AND status = 'booked'",
        (doctor_id, date),
    ).fetchall()
    booked = [r["time"] for r in rows]   # ['10:00', ...]

    # 4) Bütün saatlerden dolu olanları çıkar.
    free = []
    for s in all_slots:
        if s not in booked:
            free.append(s)
    return free


# Kendi kendini kontrol: python src/booking.py  →  hata yoksa "OK" yazar.
if __name__ == "__main__":
    assert to_minutes("09:30") == 570
    assert to_hhmm(570) == "09:30"
    assert to_hhmm(540) == "09:00"
    assert make_slots("09:00", "12:00", 30) == ["09:00", "09:30", "10:00", "10:30", "11:00", "11:30"]
    assert make_slots("13:00", "17:00", 45) == ["13:00", "13:45", "14:30", "15:15", "16:00"]
    print("1. adım OK")

    # 2. adım: ayrı bir deneme veritabanı kur (asıl clinic.db'ye dokunmaz).
    import os
    from db import get_connection
    from seed import seed
    seed("test_booking.db")
    conn = get_connection("test_booking.db")

    # 2026-12-14 Pazartesi: Dr. Selin (id=1) 09:00-12:00, 30 dk çalışıyor → 6 saat.
    assert free_slots(conn, 1, "2026-12-14") == ["09:00", "09:30", "10:00", "10:30", "11:00", "11:30"]
    # 2026-12-12 Cumartesi: kimse çalışmıyor.
    assert free_slots(conn, 1, "2026-12-12") == []
    # 10:00 alınınca listeden düşmeli.
    conn.execute("INSERT INTO appointments (doctor_id, patient_id, date, time) VALUES (1, 1, '2026-12-14', '10:00')")
    assert "10:00" not in free_slots(conn, 1, "2026-12-14")
    assert len(free_slots(conn, 1, "2026-12-14")) == 5

    conn.close()
    os.remove("test_booking.db")
    print("2. adım OK")

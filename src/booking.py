"""Booking rules: free slots, booking, cancelling, waiting list."""

# =============================================================================
# booking.py — RANDEVU KURALLARI
#
# Projenin "beyni". Web sayfaları (app.py) buradaki fonksiyonları çağıracak.
# Bu dosya HTML bilmez; sadece veritabanı ve kurallarla ilgilenir.
# =============================================================================

import datetime
import sqlite3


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


# --- 3. ADIM: RANDEVU ALMAK --------------------------------------------------

def book(conn, doctor_id, patient_id, date, time):
    """Book an appointment and return its id. Raise ValueError if not allowed."""
    # 1) Geçmişe randevu verilmez. (Tarihler < ile karşılaştırılabilir.)
    if datetime.date.fromisoformat(date) < datetime.date.today():
        raise ValueError("Cannot book a date in the past")

    # 2) Saat boş değilse (dolu, mesai dışı ya da 09:10 gibi plan dışı) reddet.
    if time not in free_slots(conn, doctor_id, date):
        raise ValueError("This time is not available")

    # Kaydet. Veritabanı yine de reddederse (ör. hastanın aynı saatte BAŞKA bir
    # doktorda randevusu var → db.py'deki one_booking_per_patient_slot kuralı),
    # sqlite3.IntegrityError gelir; onu yakalayıp anlaşılır bir mesaja çeviriyoruz.
    try:
        cur = conn.execute(
            "INSERT INTO appointments (doctor_id, patient_id, date, time) VALUES (?, ?, ?, ?)",
            (doctor_id, patient_id, date, time),
        )
    except sqlite3.IntegrityError:
        raise ValueError("You already have an appointment at this time")
    conn.commit()
    return cur.lastrowid   # yeni randevunun id'si


# --- 4. ADIM: İPTAL ----------------------------------------------------------

def cancel(conn, appointment_id):
    """Cancel an appointment. If someone is waiting for that day, give them the
    freed time. Return the waiting patient's new appointment id, or None."""
    appt = conn.execute(
        "SELECT doctor_id, date, time FROM appointments WHERE id = ? AND status = 'booked'",
        (appointment_id,),
    ).fetchone()
    if appt is None:
        raise ValueError("Appointment not found or already cancelled")

    # Silmiyoruz, sadece durumunu değiştiriyoruz (geçmiş + istatistik için).
    conn.execute("UPDATE appointments SET status = 'cancelled' WHERE id = ?", (appointment_id,))

    # Bekleme listesi: o doktor + o gün için bekleyenler, ilk yazılan önce (id sırası).
    waiting = conn.execute(
        "SELECT id, patient_id FROM waiting_list WHERE doctor_id = ? AND date = ? ORDER BY id",
        (appt["doctor_id"], appt["date"]),
    ).fetchall()

    for w in waiting:
        try:
            # book() aynı kuralları kontrol eder ve commit eder (iptal de onunla birlikte kaydolur).
            new_id = book(conn, appt["doctor_id"], w["patient_id"], appt["date"], appt["time"])
        except ValueError:
            continue   # bu kişi o saatte başka yerde → sıradakini dene
        conn.execute("DELETE FROM waiting_list WHERE id = ?", (w["id"],))
        conn.commit()
        return new_id

    conn.commit()   # bekleyen yoksa sadece iptali kaydet
    return None


# --- 5. ADIM: DEĞİŞTİRMEK ----------------------------------------------------

def change(conn, appointment_id, new_date, new_time):
    """Move an appointment to a new date/time (same doctor). Return the new id."""
    appt = conn.execute(
        "SELECT doctor_id, patient_id FROM appointments WHERE id = ? AND status = 'booked'",
        (appointment_id,),
    ).fetchone()
    if appt is None:
        raise ValueError("Appointment not found or already cancelled")

    # Önce yenisini al: olmazsa hata fırlar ve eski randevu OLDUĞU GİBİ kalır.
    new_id = book(conn, appt["doctor_id"], appt["patient_id"], new_date, new_time)
    cancel(conn, appointment_id)   # sonra eskisini iptal et (boşalan saat bekleyene gider)
    return new_id


# --- 6. ADIM: BEKLEME LİSTESİ ------------------------------------------------

def join_waiting_list(conn, doctor_id, patient_id, date):
    """Put a patient on the waiting list for a FULL day. Return the entry id."""
    if datetime.date.fromisoformat(date) < datetime.date.today():
        raise ValueError("Cannot wait for a date in the past")

    weekday = datetime.date.fromisoformat(date).weekday()
    works = conn.execute(
        "SELECT 1 FROM schedules WHERE doctor_id = ? AND weekday = ?", (doctor_id, weekday)
    ).fetchone()
    if works is None:
        raise ValueError("The doctor does not work on this day")
    if free_slots(conn, doctor_id, date):   # liste boş değilse = boş saat var
        raise ValueError("There are free times on this day, book one of them")

    try:
        cur = conn.execute(
            "INSERT INTO waiting_list (doctor_id, patient_id, date) VALUES (?, ?, ?)",
            (doctor_id, patient_id, date),
        )
    except sqlite3.IntegrityError:   # db.py: UNIQUE (doctor_id, patient_id, date)
        raise ValueError("You are already on the waiting list for this day")
    conn.commit()
    return cur.lastrowid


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
    print("2. adım OK")

    # 3. adım: book. Testin her gün çalışması için "gelecek pazartesi"yi hesaplıyoruz.
    today = datetime.date.today()
    monday = str(today + datetime.timedelta(days=7 - today.weekday()))

    def rejected(*args):
        """True if book(...) raises ValueError (yani reddederse)."""
        try:
            book(conn, *args)
            return False
        except ValueError:
            return True

    appt_id = book(conn, 1, 2, monday, "09:00")         # Dr. Selin, hasta 2 → kabul
    assert isinstance(appt_id, int)
    assert "09:00" not in free_slots(conn, 1, monday)
    assert rejected(1, 3, monday, "09:00")              # aynı saat dolu
    assert rejected(3, 2, monday, "09:00")              # hasta 2 aynı saatte başka doktorda
    assert rejected(1, 3, monday, "09:10")              # mesai planında böyle saat yok
    assert rejected(1, 3, "2020-01-06", "09:00")        # geçmiş tarih
    print("3. adım OK")

    # 4-6. adım: Dr. Selin'in (id=1) o pazartesisini tamamen doldur.
    ids = {}
    for i, t in enumerate(free_slots(conn, 1, monday)):  # 09:30 ... 11:30 (09:00 zaten hasta 2'de)
        ids[t] = book(conn, 1, 10 + i, monday, t)
    assert free_slots(conn, 1, monday) == []

    w = conn.execute  # kısaltma
    try:
        join_waiting_list(conn, 1, 3, "2020-01-06"); assert False
    except ValueError:
        pass
    join_waiting_list(conn, 1, 3, monday)                 # hasta 3 sıraya girdi
    try:
        join_waiting_list(conn, 1, 3, monday); assert False   # iki kez giremez
    except ValueError:
        pass

    # Hasta 2 iptal eder → 09:00 hasta 3'e otomatik verilir, bekleme listesi boşalır.
    new_id = cancel(conn, appt_id)
    assert new_id is not None
    assert w("SELECT patient_id, time FROM appointments WHERE id = ?", (new_id,)).fetchone()[:] == (3, "09:00")
    assert w("SELECT count(*) FROM waiting_list").fetchone()[0] == 0
    try:
        cancel(conn, appt_id); assert False                # iki kez iptal edilemez
    except ValueError:
        pass
    print("4. adım OK (iptal + bekleme listesi)")

    # Değiştirme: hasta 3 randevusunu Dr. Selin'in çarşamba 09:00'ına taşır.
    wednesday = str(datetime.date.fromisoformat(monday) + datetime.timedelta(days=2))
    moved = change(conn, new_id, wednesday, "09:00")
    assert w("SELECT status FROM appointments WHERE id = ?", (new_id,)).fetchone()[0] == "cancelled"
    assert w("SELECT date FROM appointments WHERE id = ?", (moved,)).fetchone()[0] == wednesday
    try:
        change(conn, moved, wednesday, "09:10"); assert False  # geçersiz saat → hata
    except ValueError:
        pass
    assert w("SELECT status FROM appointments WHERE id = ?", (moved,)).fetchone()[0] == "booked"  # eskisi duruyor
    print("5. adım OK (değiştirme)")

    conn.close()
    os.remove("test_booking.db")

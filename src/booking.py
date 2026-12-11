"""Booking rules: free slots, booking, cancelling, waiting list."""

# =============================================================================
# booking.py — RANDEVU KURALLARI
#
# Projenin "beyni". Web sayfaları (app.py) buradaki fonksiyonları çağıracak.
# Bu dosya HTML bilmez; sadece veritabanı ve kurallarla ilgilenir.
# =============================================================================

import datetime
import sqlite3

from reminders import notify_promoted, schedule_reminder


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
    schedule_reminder(conn, cur.lastrowid)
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
        notify_promoted(conn, new_id)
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

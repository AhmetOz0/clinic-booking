"""Booking rules: free slots, booking, cancelling, waiting list."""

# =============================================================================
# booking.py — RANDEVU KURALLARI
#
# Projenin "beyni". Web sayfaları (app.py) buradaki fonksiyonları çağıracak.
# Bu dosya HTML bilmez; sadece veritabanı ve kurallarla ilgilenir.
# =============================================================================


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


# Kendi kendini kontrol: python src/booking.py  →  hata yoksa "OK" yazar.
if __name__ == "__main__":
    assert to_minutes("09:30") == 570
    assert to_hhmm(570) == "09:30"
    assert to_hhmm(540) == "09:00"
    assert make_slots("09:00", "12:00", 30) == ["09:00", "09:30", "10:00", "10:30", "11:00", "11:30"]
    assert make_slots("13:00", "17:00", 45) == ["13:00", "13:45", "14:30", "15:15", "16:00"]
    print("OK")

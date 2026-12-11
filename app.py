"""Flask web application: the entry point. Run from the project folder:  python app.py"""

# =============================================================================
# app.py — WEB SİTESİ (projenin "kapısı")
#
# Bu dosya karar vermez; src/ içindeki fonksiyonları çağırır ve sonucu HTML
# sayfası olarak gösterir.
#   route    → "şu adrese gelene şu fonksiyon cevap verir"
#   template → templates/ klasöründeki HTML; {{ ... }} boşluklarını Python doldurur
#   session  → tarayıcının "kim olduğunu" hatırlaması (login yerine)
# =============================================================================

import os
import sys
import datetime

from flask import Flask, flash, redirect, render_template, request, session, url_for

# src/ klasöründeki modülleri (db, booking ...) import edebilmek için.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))
from db import DB_PATH, get_connection  # noqa: E402
import stats  # noqa: E402

app = Flask(__name__)
# session'ı imzalamak için gerekli bir anahtar.
# shortcut: sabit anahtar sadece ders projesi için; gerçek sistemde ortam değişkeninden okunur.
app.secret_key = "se307-clinic-dev"
# Hangi veritabanı kullanılacak. Testler bunu geçici bir dosyayla değiştirir.
app.config["DB_PATH"] = DB_PATH

# Rol → hangi tablodan seçilir. Kullanıcının yazdığı metin SQL'e girmesin diye sabit sözlük.
ROLE_TABLES = {"patient": "patients", "doctor": "doctors"}
DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


# --- ORTAK SAYFALAR ----------------------------------------------------------

@app.route("/")
def home():
    """Ana sayfa: 'Ben şu hastayım / şu doktorum' seçimi."""
    conn = get_connection(app.config["DB_PATH"])
    patients = conn.execute("SELECT id, name FROM patients ORDER BY name").fetchall()
    doctors = conn.execute("SELECT id, name, specialty FROM doctors ORDER BY name").fetchall()
    conn.close()
    return render_template("home.html", patients=patients, doctors=doctors)


@app.route("/choose", methods=["POST"])
def choose():
    """Formdan gelen seçimi kontrol et ve session'a yaz."""
    role = request.form.get("role", "")
    person_id = request.form.get("person_id", "")

    # Girdi doğrulama: rol bilinen bir rol mü, id bir sayı mı, o kişi gerçekten var mı?
    if role not in ROLE_TABLES or not person_id.isdigit():
        flash("Please choose a person from the list.")
        return redirect(url_for("home"))
    conn = get_connection(app.config["DB_PATH"])
    found = conn.execute(f"SELECT id FROM {ROLE_TABLES[role]} WHERE id = ?", (int(person_id),)).fetchone()
    conn.close()
    if found is None:
        flash("This person does not exist.")
        return redirect(url_for("home"))

    session["role"] = role
    session["user_id"] = int(person_id)
    return redirect(url_for(role + "_home"))   # patient_home veya doctor_home


@app.route("/logout")
def logout():
    """Seçimi unut ve ana sayfaya dön."""
    session.clear()
    return redirect(url_for("home"))


# --- HASTA SAYFALARI ---------------------------------------------------------

@app.route("/patient")
def patient_home():
    # Yer tutucu: gerçek hasta sayfası buraya gelecek.
    return "Patient pages will be here. <a href='/'>Back</a>"


# --- DOKTOR + İSTATİSTİK SAYFALARI -------------------------------------------

# Lists the doctors booked appointments for today and next 7 days.
@app.route("/doctor")
def doctor_home():
    # Checks if role is doctor
    if session.get("role") != "doctor":
        flash("You are not a doctor")
        return redirect(url_for("home"))

    # Date arrangement
    view = request.args.get("view", "day")
    start = datetime.date.today()
    end = start + datetime.timedelta(days=6) if view == "week" else start

    # Connect to DB
    conn = get_connection(app.config["DB_PATH"])
    appointments = conn.execute(
        "SELECT appointments.date, appointments.time, patients.name "
        "FROM appointments JOIN patients ON appointments.patient_id = patients.id "
        "WHERE appointments.doctor_id = ? AND status = 'booked' AND date BETWEEN ? AND ? "
        "ORDER BY date, time",
        (session["user_id"], str(start), str(end)),
    ).fetchall()
    conn.close()
    return render_template("doctor_home.html", appointments=appointments, view=view)

# Raises error if the working hours entered by a doctor are not valid.
def check_hours(weekday, start_time, end_time, slot_minutes):
    if weekday not in range(7):
        raise ValueError("Invalid day")
    
    datetime.datetime.strptime(start_time, "%H:%M")
    datetime.datetime.strptime(end_time, "%H:%M")
    if len(start_time) != 5 or len(end_time) != 5:
        raise ValueError("Time must be HH:MM")

    if start_time >= end_time:
        raise ValueError("Start time must be before end time")
    if not 10 <= slot_minutes <= 120:
        raise ValueError("Slot minute is invalid") 



# Shows the doctors weekly working hours.
@app.route("/doctor/hours", methods=["GET", "POST"])
def doctor_hours():
    # Checks if role is doctor
    if session.get("role") != "doctor":
        flash("You are not a doctor")
        return redirect(url_for("home"))
    # Connect DB
    conn = get_connection(app.config["DB_PATH"])
    if request.method == "POST":
        try:
            weekday = int(request.form.get("weekday", ""))
            start_time = request.form.get("start_time", "")
            end_time = request.form.get("end_time", "")
            slot_minutes = int(request.form.get("slot_minutes", ""))
            if start_time == "" and end_time == "":
                conn.execute(
                    "DELETE FROM schedules WHERE doctor_id = ? AND weekday = ?",
                    (session["user_id"], weekday),
                )
            else:
                check_hours(weekday, start_time, end_time, slot_minutes)
                conn.execute(
                    "INSERT INTO schedules (doctor_id, weekday, start_time, end_time, slot_minutes) "
                    "VALUES (?, ?, ?, ?, ?) "
                    "ON CONFLICT (doctor_id, weekday) DO UPDATE SET "
                    "start_time = excluded.start_time, end_time = excluded.end_time, "
                    "slot_minutes = excluded.slot_minutes",
                    (session["user_id"], weekday, start_time, end_time, slot_minutes),
                )
            conn.commit()
            flash("Saved")
        except ValueError as e:
            flash(str(e))


    rows = conn.execute(
        "SELECT weekday, start_time, end_time, slot_minutes "
        "FROM schedules WHERE doctor_id = ?",
        (session["user_id"],),
    ).fetchall()
    conn.close()
    hours = {row["weekday"]: row for row in rows}
    return render_template("doctor_hours.html", hours=hours)

# Shows usage statistics and bar charts.
@app.route("/stats")
def stats_page():
    # Connect to DB
    conn = get_connection(app.config["DB_PATH"])

    start = datetime.date.today()
    end = start + datetime.timedelta(days=29)

    charts = [
        stats.bar_chart(stats.appointments_per_doctor(conn), "Appointments per doctor"),
        stats.bar_chart(
            stats.appointments_per_weekday(conn).rename(index=dict(enumerate(DAY_NAMES))),
            "Appointments per weekday",
        ),
        stats.bar_chart(stats.occupancy_rate(conn, str(start), str(end)), "Occupancy rate (%)"),
    ]

    cancel_rate = stats.cancellation_rate(conn)
    conn.close()
    return render_template("stats.html", charts=charts, cancel_rate=cancel_rate, start=start, end=end)


if __name__ == "__main__":
    # debug=True: kod değişince sunucu kendini yeniler, hatayı tarayıcıda gösterir.
    # port=5001: macOS'ta 5000 numaralı kapıyı AirPlay kullanıyor.
    app.run(debug=True, port=5001)

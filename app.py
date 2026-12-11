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
import booking  # noqa: E402
import reminders  # noqa: E402
import stats  # noqa: E402
from validation import validate_date, validate_id, validate_time  # noqa: E402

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
    """Hasta ana sayfası: doktorları listeler ve uzmanlığa göre filtreler."""
    if session.get("role") != "patient" or not session.get("user_id"):
        return redirect(url_for("home"))

    specialty = request.args.get("specialty", "").strip()
    conn = get_connection(app.config["DB_PATH"])
    try:
        specialties_rows = conn.execute(
            "SELECT DISTINCT specialty FROM doctors WHERE specialty IS NOT NULL ORDER BY specialty"
        ).fetchall()
        specialties = [row["specialty"] for row in specialties_rows]

        if specialty:
            doctors = conn.execute(
                "SELECT * FROM doctors WHERE specialty = ? ORDER BY name",
                (specialty,),
            ).fetchall()
        else:
            doctors = conn.execute("SELECT * FROM doctors ORDER BY name").fetchall()
    finally:
        conn.close()

    return render_template(
        "patient_doctors.html",
        doctors=doctors,
        specialties=specialties,
        selected_specialty=specialty,
    )


@app.route("/patient/book/<int:doctor_id>", methods=["GET", "POST"])
def patient_book(doctor_id):
    """Seçilen doktor için uygun saatleri gösterir, randevu alır veya bekleme listesine ekler."""
    if session.get("role") != "patient" or not session.get("user_id"):
        return redirect(url_for("home"))

    conn = get_connection(app.config["DB_PATH"])
    try:
        valid_doctor_id = validate_id(doctor_id, "doctor_id")
        doctor = conn.execute(
            "SELECT * FROM doctors WHERE id = ?",
            (valid_doctor_id,),
        ).fetchone()
        if doctor is None:
            flash("Doctor not found.")
            return redirect(url_for("patient_home"))

        selected_date = (
            request.form.get("date")
            or request.args.get("date")
            or ""
        ).strip()
        slots = []
        valid_date = None

        if selected_date:
            try:
                valid_date = validate_date(selected_date)
                slots = booking.free_slots(conn, valid_doctor_id, valid_date)
            except ValueError as exc:
                flash(str(exc))

        if request.method == "POST":
            action = request.form.get("action", "book")
            patient_id = validate_id(session["user_id"], "patient_id")

            try:
                if not valid_date:
                    valid_date = validate_date(request.form.get("date", ""))

                if action == "waitlist":
                    booking.join_waiting_list(conn, valid_doctor_id, patient_id, valid_date)
                    conn.commit()
                    flash("Added to the waiting list for this date.")
                    return redirect(url_for("patient_book", doctor_id=valid_doctor_id, date=valid_date))

                selected_time = validate_time(request.form.get("time", ""))
                booking.book(conn, valid_doctor_id, patient_id, valid_date, selected_time)
                conn.commit()
                flash("Appointment booked successfully.")
                return redirect(url_for("patient_appointments"))
            except ValueError as exc:
                conn.rollback()
                flash(str(exc))
                if valid_date:
                    slots = booking.free_slots(conn, valid_doctor_id, valid_date)

        return render_template(
            "patient_book.html",
            doctor=doctor,
            selected_date=valid_date or selected_date,
            slots=slots,
        )
    finally:
        conn.close()


@app.route("/patient/appointments", methods=["GET", "POST"])
def patient_appointments():
    """Hastanın randevularını listeler, değiştirme ve iptal işlemlerini yönetir."""
    if session.get("role") != "patient" or not session.get("user_id"):
        return redirect(url_for("home"))

    conn = get_connection(app.config["DB_PATH"])
    try:
        patient_id = validate_id(session["user_id"], "patient_id")

        if request.method == "POST":
            action = request.form.get("action", "")
            try:
                appointment_id = validate_id(request.form.get("appointment_id", ""), "appointment_id")
                appt = conn.execute(
                    "SELECT id, patient_id FROM appointments WHERE id = ?",
                    (appointment_id,),
                ).fetchone()
                if appt is None or appt["patient_id"] != patient_id:
                    raise ValueError("You can only manage your own appointments.")

                if action == "cancel":
                    promoted_id = booking.cancel(conn, appointment_id)
                    conn.commit()
                    if promoted_id is not None:
                        flash("Appointment cancelled; a patient from the waiting list was assigned.")
                    else:
                        flash("Appointment cancelled.")
                elif action == "change":
                    new_date = validate_date(request.form.get("new_date", ""))
                    new_time = validate_time(request.form.get("new_time", ""))
                    booking.change(conn, appointment_id, new_date, new_time)
                    conn.commit()
                    flash("Appointment updated.")
                else:
                    flash("Invalid action.")
            except ValueError as exc:
                conn.rollback()
                flash(str(exc))

            return redirect(url_for("patient_appointments"))

        appointments = conn.execute(
            """
            SELECT a.id, a.doctor_id, a.date, a.time, a.status, d.name AS doctor_name, d.specialty
            FROM appointments a
            JOIN doctors d ON d.id = a.doctor_id
            WHERE a.patient_id = ?
            ORDER BY a.date DESC, a.time DESC
            """,
            (patient_id,),
        ).fetchall()

        return render_template("patient_appointments.html", appointments=appointments)
    finally:
        conn.close()


@app.route("/patient/inbox")
def patient_inbox():
    if session.get("role") != "patient" or not session.get("user_id"):
        return redirect(url_for("home"))

    conn = get_connection(app.config["DB_PATH"])
    try:
        patient_id = validate_id(session["user_id"], "patient_id")
        messages = reminders.inbox(conn, patient_id)
    finally:
        conn.close()

    return render_template("patient_inbox.html", messages=messages)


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
            slot_text = request.form.get("slot_minutes", "")
            if start_time == "" and end_time == "":
                conn.execute(
                    "DELETE FROM schedules WHERE doctor_id = ? AND weekday = ?",
                    (session["user_id"], weekday),
                )
            else:
                if not slot_text.isdigit():
                    raise ValueError("Slot minutes must be a number")
                slot_minutes = int(slot_text)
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
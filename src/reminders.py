import datetime

FORMAT = "%Y-%m-%d %H:%M"


def schedule_reminder(conn, appointment_id):
    # Get data from db
    row = conn.execute(
        "SELECT appointments.date, appointments.time, doctors.name "
        "FROM doctors JOIN appointments ON appointments.doctor_id = doctors.id "
        "WHERE appointments.id = ?",
        (appointment_id,),
    ).fetchone()

    # Get date, time and merge into 1
    date = row["date"]
    time = row["time"]

    date_and_time = f"{date} {time}"
    stripped = datetime.datetime.strptime(date_and_time, FORMAT)

    # Remove 24 hr from time (Reminder had to sent 1 day before !!!)
    # And convert into TEXT
    send_at = (stripped - datetime.timedelta(hours=24)).strftime(FORMAT)

    # Create message
    message = f"Reminder: your appointment with {row['name']} is on {date} at {time}."

    # Save values into db
    conn.execute(
        "INSERT INTO reminders (appointment_id, send_at, message) VALUES (?, ?, ?)",
        (appointment_id, send_at, message),
    )
    conn.commit()

def notify_promoted(conn, appointment_id):
    pass


def send_due(conn, now=None):
    pass


def inbox(conn, patient_id):
    pass

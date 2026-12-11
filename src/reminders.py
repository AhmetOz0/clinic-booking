import datetime

FORMAT = "%Y-%m-%d %H:%M"

def read_appointment(conn, appointment_id):
    # Get data from db
    row = conn.execute(
        "SELECT appointments.date, appointments.time, doctors.name "
        "FROM doctors JOIN appointments ON appointments.doctor_id = doctors.id "
        "WHERE appointments.id = ?",
        (appointment_id,),
    ).fetchone()

    return row

# Saves a reminder to be sent 24 hours before the appointment.
def schedule_reminder(conn, appointment_id):

    # Get row from read_appointment
    row = read_appointment(conn, appointment_id)

    # Get date, time and merge into 1
    date = row["date"]
    time = row["time"]

    date_and_time = f"{date} {time}"
    stripped = datetime.datetime.strptime(date_and_time, FORMAT)

    # Remove 24 hr from time (reminder must be sent 1 day before)
    # and convert into TEXT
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
    row = read_appointment(conn, appointment_id)

    send_at = datetime.datetime.now().strftime(FORMAT)
    
    message = f"From the waiting list: you got an appointment with {row['name']} on {row['date']} at {row['time']}."

    # Save values into db
    conn.execute(
        "INSERT INTO reminders (appointment_id, send_at, message) VALUES (?, ?, ?)",
        (appointment_id, send_at, message),
    )
    conn.commit()
def send_due(conn, now=None):
    # Get current time if None
    if now is None:
        now = datetime.datetime.now().strftime(FORMAT)
    
    conn.execute(
        "UPDATE reminders SET sent = 1 "
        "WHERE sent = 0 AND send_at <= ? "
        "AND appointment_id IN (SELECT id FROM appointments WHERE status = 'booked')",
        (now,)
    )
    conn.commit()

def inbox(conn, patient_id):
    send_due(conn)
    # Send to patient inbox
    return conn.execute(
        "SELECT reminders.message, reminders.send_at "
        "FROM reminders JOIN appointments ON reminders.appointment_id = appointments.id "
        "WHERE patient_id = ? AND sent = 1 "
        "ORDER BY reminders.send_at DESC",
        (patient_id,)
    ).fetchall()

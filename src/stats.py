from booking import make_slots
import pandas as pd

def appointments_per_doctor(conn):
    df = pd.read_sql(
        
        "SELECT name "
        "FROM doctors JOIN appointments ON appointments.doctor_id = doctors.id "
        "WHERE status = 'booked' ",

        conn,

    )

    return df["name"].value_counts()

def appointments_per_weekday(conn):

    # Bring booked appointments
    df = pd.read_sql(
        "SELECT date "
        "FROM appointments "
        "WHERE status = 'booked'",
        conn,
    )
    days = pd.to_datetime(df["date"]).dt.dayofweek

    return days.value_counts().sort_index()


def cancellation_rate(conn):
    df = pd.read_sql("SELECT status FROM appointments", conn)
    if len(df) == 0:
        return 0
    return (df["status"] == "cancelled").mean() * 100

def count_slots(conn, doctor_id, start, end):
    total = 0
    for day in pd.date_range(start, end):
        row = conn.execute(
            "SELECT start_time, end_time, slot_minutes FROM schedules WHERE doctor_id = ? AND weekday = ?",
            (doctor_id, day.weekday()),
        ).fetchone()
        if row:
            total += len(make_slots(row["start_time"], row["end_time"], row["slot_minutes"]))
    return total
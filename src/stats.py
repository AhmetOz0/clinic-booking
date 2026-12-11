import base64
import io
import pandas as pd

from matplotlib.figure import Figure
from booking import make_slots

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
    days = pd.to_datetime(df["date"]).dt.day_of_week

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

def occupancy_rate(conn, start, end):
    rates = {}
    for doctor in conn.execute("SELECT id, name FROM doctors").fetchall():
        total = count_slots(conn, doctor["id"], start, end)
        booked = conn.execute(
            "SELECT COUNT(*) FROM appointments "
            "WHERE doctor_id = ? AND status = 'booked' AND date BETWEEN ? AND ?",
            (doctor["id"], start, end),
        ).fetchone()[0]
        rates[doctor["name"]] = booked / total * 100 if total else 0
    return pd.Series(rates)

def bar_chart(data, title):
    figure = Figure(figsize=(8, 4))
    axes = figure.subplots()
    axes.bar(data.index.astype(str), data.values)
    axes.set_title(title)
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png", bbox_inches="tight")
    return base64.b64encode(buffer.getvalue()).decode()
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
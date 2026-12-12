# -*- coding: utf-8 -*-

import sqlite3
from datetime import datetime


DB_NAME = "momoguard.db"



# =====================================
# Create Database
# =====================================

def init_database():

    conn = sqlite3.connect(DB_NAME)

    cursor = conn.cursor()


    cursor.execute("""
    CREATE TABLE IF NOT EXISTS fire_events (

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        timestamp TEXT,

        event_type TEXT,

        confidence REAL,

        image_url TEXT,

        status TEXT

    )
    """)


    conn.commit()

    conn.close()




# =====================================
# Save Detection Event
# =====================================

def save_event(
    confidence,
    image_url,
    event_type="UNKNOWN"
):


    conn = sqlite3.connect(DB_NAME)

    cursor = conn.cursor()



    time_now = datetime.now().strftime(
        "%d/%m/%Y %H:%M:%S"
    )



    # Normalize type

    event_type = str(event_type).upper()


    if event_type not in [
        "FIRE",
        "SMOKE"
    ]:

        event_type = "UNKNOWN"




    cursor.execute(
        """
        INSERT INTO fire_events
        (
            timestamp,
            event_type,
            confidence,
            image_url,
            status
        )

        VALUES (?,?,?,?,?)

        """,

        (

            time_now,

            event_type,

            confidence,

            image_url,

            "LINE SENT"

        )

    )


    conn.commit()

    conn.close()




# =====================================
# LINE History
# =====================================

def get_fire_history(limit=5):


    conn = sqlite3.connect(DB_NAME)

    cursor = conn.cursor()


    cursor.execute(
        """

        SELECT

        timestamp,
        event_type,
        confidence,
        image_url,
        status


        FROM fire_events


        ORDER BY id DESC


        LIMIT ?

        """,

        (limit,)

    )


    data = cursor.fetchall()


    conn.close()


    return data




# =====================================
# Dashboard History
# =====================================

def get_all_history():


    conn = sqlite3.connect(DB_NAME)

    cursor = conn.cursor()



    cursor.execute(
        """

        SELECT

        id,
        timestamp,
        event_type,
        confidence,
        image_url,
        status


        FROM fire_events


        ORDER BY id DESC


        """

    )


    data = cursor.fetchall()


    conn.close()


    return data




# =====================================
# Count Event
# =====================================

def get_event_count():


    conn = sqlite3.connect(DB_NAME)

    cursor = conn.cursor()


    cursor.execute(
        """

        SELECT COUNT(*)

        FROM fire_events

        """
    )


    count = cursor.fetchone()[0]


    conn.close()


    return count




# =====================================
# Summary
# =====================================

def get_event_summary():


    conn = sqlite3.connect(DB_NAME)

    cursor = conn.cursor()


    cursor.execute(
        """

        SELECT

        event_type,

        COUNT(*)


        FROM fire_events


        GROUP BY event_type


        """
    )


    data = cursor.fetchall()


    conn.close()


    return data




# =====================================
# Last Event
# =====================================

def get_last_event():


    conn = sqlite3.connect(DB_NAME)

    cursor = conn.cursor()


    cursor.execute(
        """

        SELECT *

        FROM fire_events


        ORDER BY id DESC


        LIMIT 1

        """
    )


    data = cursor.fetchone()


    conn.close()


    return data




# Start Database

init_database()
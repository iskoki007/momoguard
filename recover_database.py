
# -*- coding: utf-8 -*-

import sqlite3
from pathlib import Path

DB = Path("/home/pi/MomoGuard/momoguard.db")

conn = sqlite3.connect(str(DB))

try:
    conn.execute("BEGIN IMMEDIATE")

    rows = conn.execute("""
        SELECT id, confidence, image_url
        FROM fire_events
        WHERE UPPER(TRIM(event_type)) = 'UNKNOWN'
          AND UPPER(TRIM(confidence)) IN ('FIRE', 'SMOKE')
    """).fetchall()

    fixed = 0
    skipped = 0

    for event_id, event_type, old_image_value in rows:

        try:
            confidence = float(old_image_value)

            if not 0 <= confidence <= 1:
                skipped += 1
                continue

        except (TypeError, ValueError):
            skipped += 1
            continue

        conn.execute("""
            UPDATE fire_events
            SET event_type = ?,
                confidence = ?,
                image_url = NULL
            WHERE id = ?
        """, (
            event_type.strip().upper(),
            confidence,
            event_id
        ))

        fixed += 1

    conn.commit()

    print("Recovery completed")
    print("Fixed:", fixed)
    print("Skipped:", skipped)

except Exception:
    conn.rollback()
    raise

finally:
    conn.close()

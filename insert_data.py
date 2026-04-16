import sqlite3
import csv

conn = sqlite3.connect("database.db")
cur = conn.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS student_master (
    student_id INTEGER PRIMARY KEY,
    attendance REAL,
    marks REAL,
    assignments REAL,
    participation REAL,
    fee_status REAL,
    behavior_score REAL,
    dropout INTEGER
)
""")

# ✅ USE CORRECT FILE NAME HERE
with open("dataset.csv", "r") as file:
    reader = csv.reader(file)
    next(reader)

    for row in reader:
        # ✅ SKIP EMPTY OR WRONG ROWS
        if len(row) == 8:
            cur.execute("""
            INSERT INTO student_master 
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, row)

conn.commit()
conn.close()

print("✅ Data inserted successfully")
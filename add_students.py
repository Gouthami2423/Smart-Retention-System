import sqlite3
import pandas as pd

df = pd.read_csv("dataset.csv")

conn = sqlite3.connect("database.db")
cur = conn.cursor()

for i in range(len(df)):
    cur.execute("""
    INSERT OR IGNORE INTO students VALUES (?, ?, ?)
    """, (
        str(df.loc[i, "student_id"]),
        f"Student{df.loc[i, 'student_id']}",
        f"pass{df.loc[i, 'student_id']}"
    ))

conn.commit()
conn.close()

print("50 students added successfully")
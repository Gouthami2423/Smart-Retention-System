import sqlite3

def init_db():
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    # ---------------- STUDENTS ----------------
    cur.execute("""
    CREATE TABLE IF NOT EXISTS students (
        student_id TEXT PRIMARY KEY,
        name TEXT,
        password TEXT
    )
    """)

    # ---------------- ADMIN ----------------
    cur.execute("""
    CREATE TABLE IF NOT EXISTS admin (
        username TEXT,
        password TEXT
    )
    """)

    # default admin
    cur.execute("INSERT OR IGNORE INTO admin VALUES ('admin','admin123')")

    # ---------------- PREDICTIONS (optional old table) ----------------
    cur.execute("""
    CREATE TABLE IF NOT EXISTS predictions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT,
        attendance REAL,
        marks REAL,
        assignments REAL,
        participation REAL,
        feestatus REAL,
        behaviorscore REAL,
        risk TEXT,
        probability REAL
    )
    """)

    # ---------------- MAIN TABLE ----------------
    cur.execute("""
    CREATE TABLE IF NOT EXISTS student_progress (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT,
        attendance REAL,
        marks REAL,
        assignments REAL,
        participation REAL,
        fee_status REAL,
        behavior_score REAL,
        risk TEXT,
        probability REAL,
        suggestion TEXT,
        feedback TEXT,
        date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    conn.commit()
    conn.close()


# ---------------- UPGRADE (VERY IMPORTANT) ----------------
def upgrade_db():
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    # add new columns safely
    try:
        cur.execute("ALTER TABLE student_progress ADD COLUMN improvement REAL")
    except:
        pass

    try:
        cur.execute("ALTER TABLE student_progress ADD COLUMN intervention_applied TEXT")
    except:
        pass

    conn.commit()
    conn.close()


# ---------------- RUN ----------------
init_db()
upgrade_db()

print("✅ Database Ready Successfully")
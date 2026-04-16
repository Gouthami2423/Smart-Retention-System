from flask import Flask, render_template, request, redirect, session, url_for, flash
import sqlite3
import numpy as np
import pickle
import shap
from datetime import datetime

app = Flask(__name__)
app.secret_key = "smart_retention"

model = pickle.load(open("model.pkl", "rb"))
scaler = pickle.load(open("scaler.pkl", "rb"))
explainer = shap.TreeExplainer(model)

# ---------------- DATABASE ----------------
def get_conn():
    conn = sqlite3.connect("database.db", timeout=30, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout = 3000")
    return conn

def init_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("CREATE TABLE IF NOT EXISTS students (student_id TEXT, password TEXT)")
    cur.execute("CREATE TABLE IF NOT EXISTS admin (username TEXT, password TEXT)")

    cur.execute("""
    CREATE TABLE IF NOT EXISTS student_master (
        student_id TEXT PRIMARY KEY,
        attendance REAL,
        marks REAL,
        assignments REAL,
        participation REAL,
        fee_status REAL,
        behavior_score REAL
    )
    """)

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
        reason TEXT,
        date TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    conn.commit()
    conn.close()

init_db()

# ---------------- HOME ----------------
@app.route("/")
def home():
    return render_template("home.html")

# ---------------- LOGIN ----------------
@app.route("/student_login", methods=["POST"])
def student_login():
    sid = request.form.get("student_id")
    pwd = request.form.get("password")

    conn = get_conn()
    cur = conn.cursor()

    cur.execute("SELECT * FROM students WHERE student_id=? AND password=?", (sid, pwd))
    user = cur.fetchone()
    conn.close()

    if user:
        session["student_id"] = sid
        return redirect("/predict")

    flash("Invalid Login")
    return redirect("/")

@app.route("/admin_login", methods=["POST"])
def admin_login():
    u = request.form.get("username")
    p = request.form.get("password")

    conn = get_conn()
    cur = conn.cursor()

    cur.execute("SELECT * FROM admin WHERE username=? AND password=?", (u, p))
    user = cur.fetchone()
    conn.close()

    if user:
        session["admin"] = u
        return redirect("/dashboard")

    return render_template("home.html", error="Invalid Login")

# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# ---------------- PREDICT ----------------
@app.route("/predict", methods=["GET", "POST"])
def predict():

    if "student_id" not in session:
        return redirect("/")

    if request.method == "POST":
        d = request.form

        attendance = float(d["attendance"])
        marks = float(d["marks"])
        assignments = float(d["assignments"])
        participation = float(d["participation"])
        feestatus = float(d["feestatus"])
        behaviorscore = float(d["behaviorscore"])

        if feestatus not in [0, 1]:
            flash("Fee Status must be 0 or 1")
            return redirect("/predict")

        participation = max(1, min(10, participation))
        behaviorscore = max(1, min(10, behaviorscore))

        data = np.array([[attendance, marks, assignments,
                          participation, feestatus, behaviorscore, 0]])

        data_scaled = scaler.transform(data)

        prob = model.predict_proba(data_scaled)[0][1]
        pred = model.predict(data_scaled)[0]

        prob_percent = round(prob * 100, 2)

        if prob_percent >= 75:
            result = "High Risk"
        elif prob_percent >= 50:
            result = "Medium Risk"
        else:
            result = "Low Risk"

        # ---------------- SHAP FIX ----------------
        features = ['Attendance', 'Marks', 'Assignments', 'Participation', 'Fee Status', 'Behavior']

        try:
            shap_values = explainer.shap_values(data_scaled)

            if isinstance(shap_values, list):
                shap_vals = shap_values[1][0]
            else:
                shap_vals = shap_values[0]

            shap_vals = np.array(shap_vals).flatten()[:6]

            impact = list(zip(features, shap_vals))
            impact = sorted(impact, key=lambda x: abs(x[1]), reverse=True)

            conn = get_conn()
            cur = conn.cursor()
            cur.execute("""
                SELECT probability FROM student_progress
                WHERE student_id=?
                ORDER BY id DESC LIMIT 1
            """, (session.get("student_id"),))
            prev = cur.fetchone()
            conn.close()

            prev_prob = prev[0] if prev else prob_percent

            reasons = []

            if prob_percent > prev_prob:
                for f, v in impact:
                    if v > 0:
                        reasons.append(f"{f} is increasing the risk")
                    if len(reasons) == 3:
                        break

            elif prob_percent < prev_prob:
                for f, v in impact:
                    if v < 0:
                        reasons.append(f"{f} is reducing the risk")
                    if len(reasons) == 3:
                        break

            else:
                for f, v in impact[:3]:
                    if v > 0:
                        reasons.append(f"{f} is increasing the risk")
                    else:
                        reasons.append(f"{f} is reducing the risk")

            reason_text = ", ".join(reasons)

        except Exception as e:
            print("SHAP ERROR:", e)
            reason_text = "Model could not generate explanation"
            shap_vals = np.zeros(6)

        # ---------------- SUGGESTIONS (UNCHANGED) ----------------
        input_values = np.array([attendance, marks, assignments, participation, feestatus, behaviorscore])
        input_norm = input_values / (np.sum(input_values) + 1e-6)

        shap_abs = np.abs(shap_vals)
        shap_norm = shap_abs / (np.sum(shap_abs) + 1e-6)

        final_vals = (0.5 * shap_norm) + (0.5 * input_norm)

        importance = list(zip(features, final_vals))
        importance = sorted(importance, key=lambda x: x[1], reverse=True)

        if pred == 1:
            suggestions = []

            for feature, score in importance[:3]:

                if feature == "Attendance" and attendance < 50:
                    suggestions.append("Improve attendance through mentoring and regular follow-up.")

                elif feature == "Marks" and marks < 40:
                    suggestions.append("Provide academic tutoring and subject guidance.")

                elif feature == "Assignments" and assignments < 50:
                    suggestions.append("Encourage timely submission of assignments.")

                elif feature == "Participation" and participation < 5:
                    suggestions.append("Increase classroom engagement and participation activities.")

                elif feature == "Fee Status" and feestatus == 1:
                    suggestions.append("Consider financial counseling or fee assistance support.")

                elif feature == "Behavior" and behaviorscore < 5:
                    suggestions.append("Provide behavioral counseling and mentoring support.")

            if not suggestions:
                suggestions.append("Comprehensive academic monitoring is recommended.")

            suggestion = " ".join(suggestions)

        else:
            suggestion = "Student is performing well."

        feedback = "Pending"

        conn = get_conn()
        cur = conn.cursor()

        student_id = session.get("student_id")

        current_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        cur.execute("""
        INSERT INTO student_progress 
        (student_id, attendance, marks, assignments, participation, fee_status, behavior_score, risk, probability, suggestion, feedback, reason, date)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            student_id,
            attendance, marks, assignments,
            participation, feestatus, behaviorscore,
            result, prob_percent, suggestion, feedback, reason_text, current_date
        ))

        conn.commit()
        conn.close()

        return render_template(
            "result.html",
            prediction=result,
            prob=prob_percent,
            suggestion=suggestion,
            importance=importance
        )

    return render_template("predict.html")

# ---------------- FEEDBACK ----------------
@app.route("/update_feedback", methods=["POST"])
def update_feedback():
    id = request.form.get("id")
    feedback = request.form.get("feedback")

    conn = get_conn()
    cur = conn.cursor()

    cur.execute("UPDATE student_progress SET feedback=? WHERE id=?", (feedback, id))

    conn.commit()
    conn.close()

    return redirect("/student_dashboard")

# ---------------- STUDENT DASHBOARD ----------------
@app.route('/student_dashboard')
def student_dashboard():

    if "student_id" not in session:
        return redirect("/")

    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        SELECT *
        FROM student_progress
        WHERE student_id=?
        ORDER BY id ASC
    """, (session["student_id"],))

    data = cur.fetchall()

    total = len(data)
    high = sum(1 for d in data if d[8] == "High Risk")
    medium = sum(1 for d in data if d[8] == "Medium Risk")
    low = sum(1 for d in data if d[8] == "Low Risk")

    success_rate = round((low / total) * 100, 2) if total > 0 else 0

    improved = sum(1 for d in data if d[11] == "Improved")
    not_improved = sum(1 for d in data if d[11] == "Not Improved")

    conn.close()

    return render_template(
        "student_dashboard.html",
        data=data,
        total=total,
        high=high,
        medium=medium,
        low=low,
        success_rate=success_rate,
        improved=improved,
        not_improved=not_improved,
        insight_reason=data[-1][12] if data and data[-1][12] else "No SHAP reason available"
    )

# ---------------- ADMIN DASHBOARD ----------------
@app.route('/dashboard')
def dashboard():

    if "admin" not in session:
        return redirect("/")

    conn = get_conn()
    cur = conn.cursor()

    # ✅ GET ALL STUDENTS (ALL 50)
    cur.execute("SELECT * FROM student_master")
    students = cur.fetchall()

    processed_data = []
    high = medium = low = 0

    for s in students:
        student_id = s[0]
        attendance = s[1]
        marks = s[2]

        assignments = s[3] * 20
        participation = s[4] * 5
        fee = s[5]
        behavior = s[6]

        # ✅ CHECK IF PREDICTION EXISTS
        cur.execute("""
        SELECT risk, probability
        FROM student_progress
        WHERE student_id=?
        ORDER BY id DESC
        LIMIT 1
        """, (student_id,))

        latest = cur.fetchone()

        if latest:
            # ✅ USE STORED PREDICTION
            risk = latest[0]
            prob_percent = latest[1]

        else:
            # ✅ CALCULATE ONLY IF NO PREDICTION
            data = np.array([[attendance, marks, assignments,
                              participation, fee, behavior, 0]])

            data = scaler.transform(data)

            prob = model.predict_proba(data)[0][1]
            prob_percent = round(prob * 100, 2)

            if prob_percent >= 75:
                risk = "High Risk"
            elif prob_percent >= 50:
                risk = "Medium Risk"
            else:
                risk = "Low Risk"

        # ✅ COUNT
        if prob_percent >= 75:
            high += 1
        elif prob_percent >= 50:
            medium += 1
        else:
            low += 1

        # ✅ KEEP UI SAME
        processed_data.append((
            student_id,
            attendance,
            marks,
            s[3],
            s[4],
            fee,
            behavior,
            risk,
            prob_percent
        ))

    conn.close()

    return render_template("admin_dashboard.html",
                           data=processed_data,
                           total=len(processed_data),
                           high=high,
                           medium=medium,
                           low=low)
# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True)

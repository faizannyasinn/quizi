from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from datetime import datetime
from functools import wraps
from flask_wtf import CSRFProtect
from flask_wtf.csrf import generate_csrf
from sqlalchemy import func, desc, case, cast, Float
from urllib.parse import quote_plus
import os, re

from models import db, User, QuizResult, QuizAttempt, QuizAnswer, init_db
from quiz_data import QUIZ_BANK, QUIZ_MAP, QuizEngine

# Build SQL Server (Windows Authentication) DB URI — uses DB name exactly "QUIZI"
def build_db_uri_windows(
    server="DESKTOP-NALQG66",               # your machine/instance name
    database="QUIZI",                       # EXACT DB NAME
    driver="ODBC Driver 18 for SQL Server"  # ODBC 18
):
    conn_str = (
        "Driver={" + driver + "};"
        f"Server={server};"
        f"Database={database};"
        "Trusted_Connection=yes;"
        "Encrypt=yes;"
        "TrustServerCertificate=yes;"
    )
    return "mssql+pyodbc:///?odbc_connect=" + quote_plus(conn_str)

app = Flask(__name__)

# If QUIZI_DB_URI is set, it overrides. Otherwise, uses Windows Auth with DB=QUIZI.
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("QUIZI_DB_URI") or build_db_uri_windows()
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SECRET_KEY"] = os.environ.get("QUIZI_SECRET_KEY", "change-this-in-prod")
app.config["WTF_CSRF_TIME_LIMIT"] = None

csrf = CSRFProtect(app)
init_db(app)

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper

@app.before_request
def load_user():
    g.user = None
    uid = session.get("user_id")
    if uid:
        g.user = User.query.get(uid)

@app.context_processor
def inject_csrf_token():
    return dict(csrf_token=generate_csrf)

def classify_label(percentage):
    if percentage == 100: return "LEGEND"
    if percentage >= 90: return "EXCELLENT"
    if percentage >= 80: return "GOOD"
    if percentage >= 70: return "NOT BAD"
    return "YOU FAILED"

def validate_password(password: str):
    if len(password) < 8: return False, "Password must be at least 8 characters."
    if not re.search(r"[A-Z]", password): return False, "Include at least one uppercase letter."
    if not re.search(r"[a-z]", password): return False, "Include at least one lowercase letter."
    if not re.search(r"\d", password): return False, "Include at least one digit."
    if not re.search(r"[^\w\s]", password): return False, "Include at least one special character."
    return True, ""

@app.route("/")
def index():
    return redirect(url_for("dashboard") if g.user else url_for("login"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        confirm  = request.form.get("confirm", "").strip()

        if not username or not password:
            flash("Username and password required.", "danger")
            return render_template("register.html")

        if password != confirm:
            flash("Passwords do not match.", "danger")
            return render_template("register.html")

        ok, msg = validate_password(password)
        if not ok:
            flash(msg, "danger")
            return render_template("register.html")

        if User.query.filter_by(username=username).first():
            flash("Username already taken.", "danger")
            return render_template("register.html")

        user = User(username=username)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash("Registration successful! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        user = User.query.filter_by(username=username).first()
        if not user or not user.check_password(password):
            flash("Invalid credentials.", "danger")
            return render_template("login.html")
        session["user_id"] = user.id
        flash(f"Welcome, {user.username}!", "success")
        return redirect(url_for("dashboard"))
    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    session.clear()
    flash("Logged out.", "info")
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", username=g.user.username)

@app.route("/quiz")
@login_required
def quiz():
    difficulty = request.args.get("difficulty")
    if not difficulty:
        return render_template("quiz.html", mode="select")

    difficulty = difficulty.capitalize()
    if difficulty not in ["Easy", "Medium", "Hard"]:
        flash("Invalid difficulty selected.", "danger")
        return redirect(url_for("quiz"))

    engine = QuizEngine(QUIZ_BANK)
    questions = engine.random_questions(20, difficulty)

    attempt = QuizAttempt(
        user_id=g.user.id,
        difficulty=difficulty,
        total_questions=len(questions),
    )
    db.session.add(attempt)
    db.session.commit()

    session["current_quiz"] = {
        "attempt_id": attempt.id,
        "difficulty": difficulty,
        "qids": [q.id for q in questions],
    }

    return render_template(
        "quiz.html",
        mode="quiz",
        difficulty=difficulty,
        questions=questions,
        total=len(questions),
        seconds=180
    )

@app.route("/quiz/submit", methods=["POST"])
@login_required
def submit_quiz():
    cq = session.get("current_quiz")
    if not cq:
        flash("No active quiz found.", "warning")
        return redirect(url_for("dashboard"))

    attempt = QuizAttempt.query.get(cq.get("attempt_id"))
    if not attempt or attempt.user_id != g.user.id or attempt.submitted_at:
        flash("Invalid or already submitted attempt.", "warning")
        session.pop("current_quiz", None)
        return redirect(url_for("dashboard"))

    cheated = request.form.get("cheated") == "1"
    try:
        time_left_form = int(request.form.get("time_left"))
    except (TypeError, ValueError):
        time_left_form = None

    qids = cq.get("qids", [])
    total = len(qids)
    correct = 0
    answers_to_add = []

    for qid in qids:
        ans_raw = request.form.get(f"q_{qid}")
        selected_index = None
        if ans_raw is not None:
            try:
                selected_index = int(ans_raw)
            except ValueError:
                selected_index = None

        q = QUIZ_MAP.get(qid)
        if q:
            is_correct = (selected_index is not None and selected_index == q.correct_index)
            if is_correct:
                correct += 1

            answers_to_add.append(
                QuizAnswer(
                    attempt_id=attempt.id,
                    question_id=qid,
                    selected_index=selected_index,
                    correct_index=q.correct_index,
                    is_correct=is_correct
                )
            )

    percentage = int(round((correct / total) * 100)) if total else 0
    if cheated:
        correct, percentage = 0, 0

    elapsed = int((datetime.utcnow() - attempt.started_at).total_seconds())
    time_taken = min(elapsed, 180)
    time_left = time_left_form if isinstance(time_left_form, int) else max(0, 180 - time_taken)

    label = classify_label(percentage)

    attempt.submitted_at = datetime.utcnow()
    attempt.cheated = cheated
    attempt.time_left = time_left
    attempt.time_taken = time_taken
    attempt.score = correct
    attempt.percentage = percentage

    db.session.add_all(answers_to_add)

    saved = False
    if (not cheated) and (percentage >= 70):
        result = QuizResult(
            user_id=g.user.id,
            score=correct,
            total_questions=total,
            percentage=percentage,
            difficulty=cq.get("difficulty"),
        )
        db.session.add(result)
        saved = True

    attempt.saved = saved
    db.session.commit()

    session.pop("current_quiz", None)

    return render_template(
        "result.html",
        correct=correct,
        total=total,
        percentage=percentage,
        label=label,
        saved=saved,
        cheated=cheated,
        difficulty=cq.get("difficulty")
    )

@app.route("/history")
@login_required
def history():
    page = int(request.args.get("page", 1))
    per_page = 10
    pagination = (
        QuizResult.query
        .filter_by(user_id=g.user.id)
        .order_by(QuizResult.created_at.desc())
        .paginate(page=page, per_page=per_page, error_out=False)
    )
    return render_template("history.html", results=pagination.items, pagination=pagination)

@app.route("/leaderboard")
@login_required
def leaderboard():
    # Composite leaderboard: 70% quality (avg %), 30% volume (attempts), excluding cheated
    sub = (
        db.session.query(
            User.id.label("user_id"),
            User.username.label("username"),
            func.count(QuizAttempt.id).label("attempts"),
            func.coalesce(func.avg(QuizAttempt.percentage), 0).label("avg_pct"),
            func.coalesce(func.max(QuizAttempt.percentage), 0).label("best_pct"),
        )
        .join(QuizAttempt, QuizAttempt.user_id == User.id)
        .filter(QuizAttempt.cheated == False)
        .group_by(User.id, User.username)
        .subquery()
    )

    attempts_capped = case((sub.c.attempts >= 50, 50), else_=sub.c.attempts)
    volume_pct = (cast(attempts_capped, Float) / 50.0) * 100.0
    rank_score = (0.7 * cast(sub.c.avg_pct, Float) + 0.3 * volume_pct).label("rank_score")

    q = (
        db.session.query(
            sub.c.username,
            sub.c.attempts,
            sub.c.avg_pct,
            sub.c.best_pct,
            rank_score
        )
        .order_by(desc("rank_score"), desc(sub.c.avg_pct), desc(sub.c.best_pct), desc(sub.c.attempts))
        .limit(10)
        .all()
    )

    rows = [{
        "username": r[0],
        "attempts": int(r[1] or 0),
        "avg": round(float(r[2] or 0), 2),
        "best": int(r[3] or 0),
        "score": round(float(r[4] or 0), 2),
    } for r in q]

    return render_template("leaderboard.html", rows=rows)

if __name__ == "__main__":
    print("Using DB URI:", app.config["SQLALCHEMY_DATABASE_URI"])
    app.run(debug=True)
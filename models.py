from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

def init_db(app):
    db.init_app(app)
    with app.app_context():
        db.create_all()

class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    results = db.relationship("QuizResult", backref="user", lazy=True)
    attempts = db.relationship("QuizAttempt", backref="user", lazy=True)

    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User {self.username}>"

class QuizResult(db.Model):
    __tablename__ = "quiz_results"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    score = db.Column(db.Integer, nullable=False)
    total_questions = db.Column(db.Integer, nullable=False)
    percentage = db.Column(db.Integer, nullable=False)
    difficulty = db.Column(db.String(16), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def grade_label(self):
        p = self.percentage
        if p == 100:
            return "LEGEND"
        elif p >= 90:
            return "EXCELLENT"
        elif p >= 80:
            return "GOOD"
        elif p >= 70:
            return "NOT BAD"
        return "YOU FAILED"

    def __repr__(self):
        return f"<Result {self.user.username} {self.percentage}%>"

class QuizAttempt(db.Model):
    __tablename__ = "quiz_attempts"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    difficulty = db.Column(db.String(16), nullable=False)
    started_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    submitted_at = db.Column(db.DateTime)
    cheated = db.Column(db.Boolean, default=False)
    time_left = db.Column(db.Integer)       # seconds left at submit
    time_taken = db.Column(db.Integer)      # seconds taken (capped 180)
    total_questions = db.Column(db.Integer)
    score = db.Column(db.Integer)
    percentage = db.Column(db.Integer)
    saved = db.Column(db.Boolean, default=False)

    answers = db.relationship("QuizAnswer", backref="attempt", cascade="all, delete-orphan", lazy=True)

    def __repr__(self):
        return f"<Attempt {self.id} User={self.user_id} {self.percentage}% saved={self.saved}>"

class QuizAnswer(db.Model):
    __tablename__ = "quiz_answers"
    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey("quiz_attempts.id"), nullable=False)
    question_id = db.Column(db.Integer, nullable=False)
    selected_index = db.Column(db.Integer, nullable=True)   # None -> not answered
    correct_index = db.Column(db.Integer, nullable=False)
    is_correct = db.Column(db.Boolean, default=False)

    def __repr__(self):
        return f"<Ans attempt={self.attempt_id} q={self.question_id} correct={self.is_correct}>"
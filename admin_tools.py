import os, csv, json, argparse
from sqlalchemy import create_engine, text
from urllib.parse import quote_plus
from contextlib import contextmanager

def build_db_uri():
    # Use explicit URI if set
    uri = os.environ.get("QUIZI_DB_URI")
    if uri:
        return uri
    # Default to SQL Server (Windows Auth) on your machine
    server = os.environ.get("MSSQL_SERVER", "DESKTOP-NALQG66")
    database = os.environ.get("MSSQL_DATABASE", "Quizi")
    driver = os.environ.get("MSSQL_DRIVER", "ODBC Driver 18 for SQL Server")
    conn_str = (
        f"Driver={{{driver}}};"
        f"Server={server};"
        f"Database={database};"
        "Trusted_Connection=yes;"
        "Encrypt=yes;"
        "TrustServerCertificate=yes;"
    )
    return "mssql+pyodbc:///?odbc_connect=" + quote_plus(conn_str)

DB_URI = build_db_uri()
engine = create_engine(DB_URI, future=True)

DDL_SQLITE = """
CREATE VIEW IF NOT EXISTS vw_user_summary AS
SELECT u.id AS user_id, u.username, u.created_at,
       COUNT(DISTINCT a.id) AS attempts,
       SUM(CASE WHEN a.cheated = 1 THEN 1 ELSE 0 END) AS cheated_attempts,
       SUM(CASE WHEN a.saved   = 1 THEN 1 ELSE 0 END) AS saved_attempts,
       COALESCE(MAX(r.percentage), 0) AS best_percentage
FROM users u
LEFT JOIN quiz_attempts a ON a.user_id = u.id
LEFT JOIN quiz_results r  ON r.user_id  = u.id
GROUP BY u.id, u.username, u.created_at;

CREATE VIEW IF NOT EXISTS vw_attempt_full AS
SELECT a.*, u.username FROM quiz_attempts a JOIN users u ON u.id = a.user_id;

CREATE VIEW IF NOT EXISTS vw_results_full AS
SELECT r.*, u.username FROM quiz_results r JOIN users u ON u.id = r.user_id;

CREATE VIEW IF NOT EXISTS vw_answer_stats AS
SELECT question_id,
       SUM(CASE WHEN is_correct = 1 THEN 1 ELSE 0 END) AS correct,
       COUNT(*) AS total,
       ROUND(100.0 * SUM(CASE WHEN is_correct = 1 THEN 1 ELSE 0 END) / COUNT(*), 1) AS correct_rate
FROM quiz_answers GROUP BY question_id;

CREATE VIEW IF NOT EXISTS vw_difficulty_stats_attempts AS
SELECT difficulty, COUNT(*) AS attempts,
       ROUND(AVG(CASE WHEN percentage IS NOT NULL THEN percentage END), 2) AS avg_percentage
FROM quiz_attempts WHERE cheated = 0 GROUP BY difficulty;

CREATE VIEW IF NOT EXISTS vw_difficulty_stats_results AS
SELECT difficulty, COUNT(*) AS saved_results,
       ROUND(AVG(percentage), 2) AS avg_percentage_saved
FROM quiz_results GROUP BY difficulty;
"""

DDL_MSSQL = """
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_results_user' AND object_id=OBJECT_ID('dbo.quiz_results'))
  CREATE INDEX idx_results_user ON dbo.quiz_results(user_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_results_created' AND object_id=OBJECT_ID('dbo.quiz_results'))
  CREATE INDEX idx_results_created ON dbo.quiz_results(created_at);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_results_percentage' AND object_id=OBJECT_ID('dbo.quiz_results'))
  CREATE INDEX idx_results_percentage ON dbo.quiz_results(percentage);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_attempts_user' AND object_id=OBJECT_ID('dbo.quiz_attempts'))
  CREATE INDEX idx_attempts_user ON dbo.quiz_attempts(user_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_attempts_started' AND object_id=OBJECT_ID('dbo.quiz_attempts'))
  CREATE INDEX idx_attempts_started ON dbo.quiz_attempts(started_at);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_attempts_saved' AND object_id=OBJECT_ID('dbo.quiz_attempts'))
  CREATE INDEX idx_attempts_saved ON dbo.quiz_attempts(saved);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_attempts_cheated' AND object_id=OBJECT_ID('dbo.quiz_attempts'))
  CREATE INDEX idx_attempts_cheated ON dbo.quiz_attempts(cheated);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_attempts_difficulty' AND object_id=OBJECT_ID('dbo.quiz_attempts'))
  CREATE INDEX idx_attempts_difficulty ON dbo.quiz_attempts(difficulty);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_answers_attempt' AND object_id=OBJECT_ID('dbo.quiz_answers'))
  CREATE INDEX idx_answers_attempt ON dbo.quiz_answers(attempt_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_answers_question' AND object_id=OBJECT_ID('dbo.quiz_answers'))
  CREATE INDEX idx_answers_question ON dbo.quiz_answers(question_id);

DROP VIEW IF EXISTS dbo.vw_user_summary;
CREATE VIEW dbo.vw_user_summary AS
SELECT
  u.id AS user_id, u.username, u.created_at,
  COUNT(DISTINCT a.id) AS attempts,
  SUM(CASE WHEN a.cheated = 1 THEN 1 ELSE 0 END) AS cheated_attempts,
  SUM(CASE WHEN a.saved   = 1 THEN 1 ELSE 0 END) AS saved_attempts,
  COALESCE(MAX(r.percentage), 0) AS best_percentage
FROM dbo.users u
LEFT JOIN dbo.quiz_attempts a ON a.user_id = u.id
LEFT JOIN dbo.quiz_results r  ON r.user_id  = u.id
GROUP BY u.id, u.username, u.created_at;

DROP VIEW IF EXISTS dbo.vw_attempt_full;
CREATE VIEW dbo.vw_attempt_full AS
SELECT a.*, u.username FROM dbo.quiz_attempts a JOIN dbo.users u ON u.id = a.user_id;

DROP VIEW IF EXISTS dbo.vw_results_full;
CREATE VIEW dbo.vw_results_full AS
SELECT r.*, u.username FROM dbo.quiz_results r JOIN dbo.users u ON u.id = r.user_id;

DROP VIEW IF EXISTS dbo.vw_answer_stats;
CREATE VIEW dbo.vw_answer_stats AS
SELECT question_id,
       SUM(CASE WHEN is_correct = 1 THEN 1 ELSE 0 END) AS correct,
       COUNT(*) AS total,
       ROUND(100.0 * SUM(CASE WHEN is_correct = 1 THEN 1 ELSE 0 END) * 1.0 / NULLIF(COUNT(*),0), 1) AS correct_rate
FROM dbo.quiz_answers GROUP BY question_id;

DROP VIEW IF EXISTS dbo.vw_difficulty_stats_attempts;
CREATE VIEW dbo.vw_difficulty_stats_attempts AS
SELECT difficulty, COUNT(*) AS attempts,
       ROUND(AVG(CAST(percentage AS float)), 2) AS avg_percentage
FROM dbo.quiz_attempts WHERE cheated = 0 GROUP BY difficulty;

DROP VIEW IF EXISTS dbo.vw_difficulty_stats_results;
CREATE VIEW dbo.vw_difficulty_stats_results AS
SELECT difficulty, COUNT(*) AS saved_results,
       ROUND(AVG(CAST(percentage AS float)), 2) AS avg_percentage_saved
FROM dbo.quiz_results GROUP BY difficulty;
"""

REPORTS = {
    "users_overview":
        "SELECT * FROM vw_user_summary ORDER BY attempts DESC, best_percentage DESC;",
    "attempts_recent":
        ("SELECT id, username, difficulty, started_at, submitted_at, score, percentage, saved, cheated, time_taken, time_left "
         "FROM vw_attempt_full ORDER BY started_at DESC OFFSET 0 ROWS FETCH NEXT 200 ROWS ONLY;")
        if engine.dialect.name == "mssql" else
        ("SELECT id, username, difficulty, started_at, submitted_at, score, percentage, saved, cheated, time_taken, time_left "
         "FROM vw_attempt_full ORDER BY started_at DESC LIMIT 200;"),
    "cheated_attempts":
        "SELECT id, username, difficulty, started_at, time_taken, percentage FROM vw_attempt_full WHERE cheated = 1 ORDER BY started_at DESC;",
    "avg_by_difficulty_attempts":
        "SELECT * FROM vw_difficulty_stats_attempts ORDER BY difficulty;",
    "question_accuracy":
        "SELECT * FROM vw_answer_stats ORDER BY correct_rate DESC;",
}

@contextmanager
def connect():
    with engine.begin() as conn:
        yield conn

def init():
    ddl = DDL_MSSQL if engine.dialect.name == "mssql" else DDL_SQLITE
    # Split on ';\n' boundaries so each statement runs cleanly
    for stmt in [s.strip() for s in ddl.strip().split(";\n") if s.strip()]:
        with connect() as conn:
            conn.execute(text(stmt + ";"))
    print(f"Admin indexes + views created/ensured for {engine.dialect.name}.")

def report(name):
    sql = REPORTS.get(name)
    if not sql:
        print("Unknown report. Available:", ", ".join(REPORTS.keys()))
        return
    with connect() as conn:
        rows = conn.execute(text(sql)).mappings().all()
        if not rows:
            print("(no rows)"); return
        headers = list(rows[0].keys())
        print(" | ".join(headers))
        print("-" * (len(" | ".join(headers)) + 4))
        for r in rows:
            print(" | ".join(str(r[h]) if r[h] is not None else "" for h in headers))

def export(fmt="csv", out="exports"):
    os.makedirs(out, exist_ok=True)
    tables = ["users", "quiz_attempts", "quiz_answers", "quiz_results"]
    with connect() as conn:
        for t in tables:
            rows = conn.execute(text(f"SELECT * FROM {t}")).mappings().all()
            path = os.path.join(out, f"{t}.{fmt}")
            if fmt == "csv":
                headers = rows[0].keys() if rows else []
                with open(path, "w", newline="", encoding="utf-8") as f:
                    w = csv.DictWriter(f, fieldnames=headers); w.writeheader()
                    for r in rows: w.writerow(dict(r))
            else:
                with open(path, "w", encoding="utf-8") as f:
                    json.dump([dict(r) for r in rows], f, ensure_ascii=False, indent=2, default=str)
            print("Wrote", path)

def sync_questions():
    # Optional: push quiz_data.py questions to a 'questions' table (for richer joins)
    from quiz_data import QUIZ_BANK
    with connect() as conn:
        if engine.dialect.name == "mssql":
            conn.execute(text("""
                IF OBJECT_ID('dbo.questions','U') IS NULL
                CREATE TABLE dbo.questions (
                  id INT PRIMARY KEY,
                  difficulty NVARCHAR(16) NOT NULL,
                  text NVARCHAR(800) NOT NULL
                );
            """))
            for q in QUIZ_BANK:
                conn.execute(text("""
                    MERGE dbo.questions AS tgt
                    USING (SELECT :id AS id, :difficulty AS difficulty, :text AS text) AS src
                    ON tgt.id = src.id
                    WHEN MATCHED THEN UPDATE SET difficulty = src.difficulty, text = src.text
                    WHEN NOT MATCHED THEN INSERT (id, difficulty, text) VALUES (src.id, src.difficulty, src.text);
                """), {"id": q.id, "difficulty": q.difficulty, "text": q.text})
        else:
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS questions (
                  id INTEGER PRIMARY KEY,
                  difficulty TEXT NOT NULL,
                  text TEXT NOT NULL
                );
            """))
            for q in QUIZ_BANK:
                conn.execute(text("""
                    INSERT INTO questions (id, difficulty, text)
                    VALUES (:id, :difficulty, :text)
                    ON CONFLICT(id) DO UPDATE SET difficulty=excluded.difficulty, text=excluded.text;
                """), {"id": q.id, "difficulty": q.difficulty, "text": q.text})
    print("questions table synced from quiz_data.py")

def main():
    ap = argparse.ArgumentParser(description="Quizi admin tools (MSSQL/SQLite)")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("init", help="Create/ensure indexes + views")
    r = sub.add_parser("report", help="Run a named report"); r.add_argument("name")
    e = sub.add_parser("export", help="Export main tables"); e.add_argument("--format", choices=["csv","json"], default="csv"); e.add_argument("--out", default="exports")
    sub.add_parser("sync_questions", help="Sync questions table from quiz_data.py")
    args = ap.parse_args()
    if args.cmd == "init": init()
    elif args.cmd == "report": report(args.name)
    elif args.cmd == "export": export(args.format, args.out)
    elif args.cmd == "sync_questions": sync_questions()
    else: ap.print_help()

if __name__ == "__main__":
    print("Using DB:", DB_URI)
    main()
-- Create DB and switch context
CREATE DATABASE QUIZI;
GO
USE QUIZI;
GO

/* ========== Tables ========== */

-- users
CREATE TABLE dbo.users (
  id            INT IDENTITY(1,1) PRIMARY KEY,
  username      NVARCHAR(64)  NOT NULL,
  password_hash NVARCHAR(255) NOT NULL,
  created_at    DATETIME2     NOT NULL DEFAULT SYSUTCDATETIME(),
  CONSTRAINT UQ_users_username UNIQUE (username)
);
GO

-- quiz_attempts (audit of every quiz)
CREATE TABLE dbo.quiz_attempts (
  id              INT IDENTITY(1,1) PRIMARY KEY,
  user_id         INT          NOT NULL,
  difficulty      NVARCHAR(16) NOT NULL,
  started_at      DATETIME2    NOT NULL DEFAULT SYSUTCDATETIME(),
  submitted_at    DATETIME2    NULL,
  cheated         BIT          NOT NULL DEFAULT 0,
  time_left       INT          NULL,
  time_taken      INT          NULL,
  total_questions INT          NULL,
  score           INT          NULL,
  percentage      INT          NULL,
  saved           BIT          NOT NULL DEFAULT 0,
  CONSTRAINT FK_attempts_user FOREIGN KEY (user_id) REFERENCES dbo.users(id) ON DELETE CASCADE
);
GO

-- quiz_answers (per-question answers)
CREATE TABLE dbo.quiz_answers (
  id             INT IDENTITY(1,1) PRIMARY KEY,
  attempt_id     INT          NOT NULL,
  question_id    INT          NOT NULL,
  selected_index INT          NULL, -- NULL => not answered
  correct_index  INT          NOT NULL,
  is_correct     BIT          NOT NULL DEFAULT 0,
  CONSTRAINT FK_answers_attempt FOREIGN KEY (attempt_id) REFERENCES dbo.quiz_attempts(id) ON DELETE CASCADE
);
GO

-- quiz_results (only saved if >=70% and not cheated)
CREATE TABLE dbo.quiz_results (
  id              INT IDENTITY(1,1) PRIMARY KEY,
  user_id         INT          NOT NULL,
  score           INT          NOT NULL,
  total_questions INT          NOT NULL,
  percentage      INT          NOT NULL,
  difficulty      NVARCHAR(16) NOT NULL,
  created_at      DATETIME2    NOT NULL DEFAULT SYSUTCDATETIME(),
  CONSTRAINT FK_results_user FOREIGN KEY (user_id) REFERENCES dbo.users(id) ON DELETE CASCADE
);
GO

-- Optional: questions (for admin joins; not required by app runtime)
CREATE TABLE dbo.questions (
  id         INT          NOT NULL PRIMARY KEY,
  difficulty NVARCHAR(16) NOT NULL,
  text       NVARCHAR(800) NOT NULL
);
GO

/* ========== Indexes (performance) ========== */

-- users
-- UNIQUE index already created by UQ_users_username

-- quiz_results
CREATE INDEX idx_results_user       ON dbo.quiz_results(user_id);
CREATE INDEX idx_results_created    ON dbo.quiz_results(created_at);
CREATE INDEX idx_results_percentage ON dbo.quiz_results(percentage);

-- quiz_attempts
CREATE INDEX idx_attempts_user       ON dbo.quiz_attempts(user_id);
CREATE INDEX idx_attempts_started    ON dbo.quiz_attempts(started_at);
CREATE INDEX idx_attempts_saved      ON dbo.quiz_attempts(saved);
CREATE INDEX idx_attempts_cheated    ON dbo.quiz_attempts(cheated);
CREATE INDEX idx_attempts_difficulty ON dbo.quiz_attempts(difficulty);

-- quiz_answers
CREATE INDEX idx_answers_attempt  ON dbo.quiz_answers(attempt_id);
CREATE INDEX idx_answers_question ON dbo.quiz_answers(question_id);
GO

/* ========== Views (admin/reporting) ========== */

-- Users + their summary
CREATE VIEW dbo.vw_user_summary AS
SELECT
  u.id AS user_id,
  u.username,
  u.created_at,
  COUNT(DISTINCT a.id) AS attempts,
  SUM(CASE WHEN a.cheated = 1 THEN 1 ELSE 0 END) AS cheated_attempts,
  SUM(CASE WHEN a.saved   = 1 THEN 1 ELSE 0 END) AS saved_attempts,
  COALESCE(MAX(r.percentage), 0) AS best_percentage
FROM dbo.users u
LEFT JOIN dbo.quiz_attempts a ON a.user_id = u.id
LEFT JOIN dbo.quiz_results r  ON r.user_id  = u.id
GROUP BY u.id, u.username, u.created_at;
GO

-- Attempt rows + username
CREATE VIEW dbo.vw_attempt_full AS
SELECT a.*, u.username
FROM dbo.quiz_attempts a
JOIN dbo.users u ON u.id = a.user_id;
GO

-- Saved results + username
CREATE VIEW dbo.vw_results_full AS
SELECT r.*, u.username
FROM dbo.quiz_results r
JOIN dbo.users u ON u.id = r.user_id;
GO

-- Question accuracy from answers
CREATE VIEW dbo.vw_answer_stats AS
SELECT
  question_id,
  SUM(CASE WHEN is_correct = 1 THEN 1 ELSE 0 END) AS correct,
  COUNT(*) AS total,
  ROUND(100.0 * SUM(CASE WHEN is_correct = 1 THEN 1 ELSE 0 END) * 1.0 / NULLIF(COUNT(*),0), 1) AS correct_rate
FROM dbo.quiz_answers
GROUP BY question_id;
GO

-- Difficulty-wise (attempts, avg %) excluding cheated
CREATE VIEW dbo.vw_difficulty_stats_attempts AS
SELECT
  difficulty,
  COUNT(*) AS attempts,
  ROUND(AVG(CAST(percentage AS float)), 2) AS avg_percentage
FROM dbo.quiz_attempts
WHERE cheated = 0
GROUP BY difficulty;
GO

-- Difficulty-wise saved result stats
CREATE VIEW dbo.vw_difficulty_stats_results AS
SELECT
  difficulty,
  COUNT(*) AS saved_results,
  ROUND(AVG(CAST(percentage AS float)), 2) AS avg_percentage_saved
FROM dbo.quiz_results
GROUP BY difficulty;
GO

-- Composite Leaderboard: 70% avg quality + 30% volume (attempts capped @50 => scaled to 100)
CREATE VIEW dbo.vw_leaderboard_composite AS
WITH perf AS (
  SELECT
    u.id AS user_id,
    u.username,
    COUNT(a.id) AS attempts,
    COALESCE(AVG(CAST(a.percentage AS float)), 0) AS avg_pct,
    COALESCE(MAX(a.percentage), 0) AS best_pct
  FROM dbo.users u
  JOIN dbo.quiz_attempts a ON a.user_id = u.id
  WHERE a.cheated = 0
  GROUP BY u.id, u.username
)
SELECT
  username,
  attempts,
  CAST(ROUND(avg_pct, 2) AS DECIMAL(5,2)) AS avg_pct,
  best_pct,
  CAST(ROUND(0.7 * avg_pct + 0.3 * (CASE WHEN attempts >= 50 THEN 100.0 ELSE attempts * 2.0 END), 2) AS DECIMAL(6,2)) AS rank_score
FROM perf;
GO

/* ========== Sample admin queries (optional to run) ========== */
-- SELECT * FROM dbo.vw_user_summary ORDER BY attempts DESC, best_percentage DESC;
-- SELECT TOP 200 id, username, difficulty, started_at, submitted_at, score, percentage, saved, cheated, time_taken, time_left
--   FROM dbo.vw_attempt_full ORDER BY started_at DESC;
-- SELECT * FROM dbo.vw_answer_stats ORDER BY correct_rate DESC;
-- SELECT TOP 10 * FROM dbo.vw_leaderboard_composite ORDER BY rank_score DESC, avg_pct DESC, best_pct DESC, attempts DESC;

USE [QUIZI];
GO
SET NOCOUNT ON;
SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

/* ========== Indexes (create if missing) ========== */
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
GO

/* ========== Views (drop if exist, then create) ========== */
DROP VIEW IF EXISTS dbo.vw_user_summary;
GO
CREATE VIEW dbo.vw_user_summary AS
SELECT
  u.id AS user_id,
  u.username,
  u.created_at,
  COUNT(DISTINCT a.id) AS attempts,
  SUM(CASE WHEN a.cheated = 1 THEN 1 ELSE 0 END) AS cheated_attempts,
  SUM(CASE WHEN a.saved   = 1 THEN 1 ELSE 0 END) AS saved_attempts,
  COALESCE(MAX(r.percentage), 0) AS best_percentage
FROM dbo.users u
LEFT JOIN dbo.quiz_attempts a ON a.user_id = u.id
LEFT JOIN dbo.quiz_results r  ON r.user_id  = u.id
GROUP BY u.id, u.username, u.created_at;
GO

DROP VIEW IF EXISTS dbo.vw_attempt_full;
GO
CREATE VIEW dbo.vw_attempt_full AS
SELECT a.*, u.username
FROM dbo.quiz_attempts a
JOIN dbo.users u ON u.id = a.user_id;
GO

DROP VIEW IF EXISTS dbo.vw_results_full;
GO
CREATE VIEW dbo.vw_results_full AS
SELECT r.*, u.username
FROM dbo.quiz_results r
JOIN dbo.users u ON u.id = r.user_id;
GO

DROP VIEW IF EXISTS dbo.vw_answer_stats;
GO
CREATE VIEW dbo.vw_answer_stats AS
SELECT
  question_id,
  SUM(CASE WHEN is_correct = 1 THEN 1 ELSE 0 END) AS correct,
  COUNT(*) AS total,
  ROUND(100.0 * SUM(CASE WHEN is_correct = 1 THEN 1 ELSE 0 END) * 1.0 / NULLIF(COUNT(*),0), 1) AS correct_rate
FROM dbo.quiz_answers
GROUP BY question_id;
GO

DROP VIEW IF EXISTS dbo.vw_difficulty_stats_attempts;
GO
CREATE VIEW dbo.vw_difficulty_stats_attempts AS
SELECT
  difficulty,
  COUNT(*) AS attempts,
  ROUND(AVG(CAST(percentage AS float)), 2) AS avg_percentage
FROM dbo.quiz_attempts
WHERE cheated = 0
GROUP BY difficulty;
GO

DROP VIEW IF EXISTS dbo.vw_difficulty_stats_results;
GO
CREATE VIEW dbo.vw_difficulty_stats_results AS
SELECT
  difficulty,
  COUNT(*) AS saved_results,
  ROUND(AVG(CAST(percentage AS float)), 2) AS avg_percentage_saved
FROM dbo.quiz_results
GROUP BY difficulty;
GO

-- Composite leaderboard (70% avg quality + 30% volume, attempts capped @50)
DROP VIEW IF EXISTS dbo.vw_leaderboard_composite;
GO
CREATE VIEW dbo.vw_leaderboard_composite AS
WITH perf AS (
  SELECT
    u.id AS user_id,
    u.username,
    COUNT(a.id) AS attempts,
    COALESCE(AVG(CAST(a.percentage AS float)), 0) AS avg_pct,
    COALESCE(MAX(a.percentage), 0) AS best_pct
  FROM dbo.users u
  JOIN dbo.quiz_attempts a ON a.user_id = u.id
  WHERE a.cheated = 0
  GROUP BY u.id, u.username
)
SELECT
  username,
  attempts,
  CAST(ROUND(avg_pct, 2) AS DECIMAL(5,2)) AS avg_pct,
  best_pct,
  CAST(ROUND(0.7 * avg_pct + 0.3 * (CASE WHEN attempts >= 50 THEN 100.0 ELSE attempts * 2.0 END), 2) AS DECIMAL(6,2)) AS rank_score
FROM perf;
GO

/* ========== Ready reports (run as needed) ========== */
-- [R1] Users overview
-- SELECT * FROM dbo.vw_user_summary ORDER BY attempts DESC, best_percentage DESC;

-- [R2] Recent attempts (latest 200)
-- SELECT TOP 200 id, username, difficulty, started_at, submitted_at, score, percentage, saved, cheated, time_taken, time_left
-- FROM dbo.vw_attempt_full ORDER BY started_at DESC;

-- [R3] Cheated attempts
-- SELECT id, username, difficulty, started_at, time_taken, percentage
-- FROM dbo.vw_attempt_full WHERE cheated = 1 ORDER BY started_at DESC;

-- [R4] Question accuracy
-- SELECT * FROM dbo.vw_answer_stats ORDER BY correct_rate DESC;

-- [R5] Daily attempts (last 90 days)
-- SELECT TOP 90 CAST(started_at AS date) AS [day], COUNT(*) AS attempts,
--   SUM(CASE WHEN saved=1 THEN 1 ELSE 0 END) AS saved,
--   SUM(CASE WHEN cheated=1 THEN 1 ELSE 0 END) AS cheated
-- FROM dbo.quiz_attempts GROUP BY CAST(started_at AS date) ORDER BY [day] DESC;

-- [R6] Leaderboard (composite)
-- SELECT TOP 10 * FROM dbo.vw_leaderboard_composite ORDER BY rank_score DESC, avg_pct DESC, best_pct DESC, attempts DESC;
SELECT COUNT(*) AS total_users FROM dbo.users;
-- Users who have at least 1 attempt
SELECT COUNT(DISTINCT user_id) AS active_users FROM dbo.quiz_attempts;

-- Attempts summary
SELECT
  COUNT(*) AS total_attempts,
  SUM(CASE WHEN cheated = 1 THEN 1 ELSE 0 END) AS cheated_attempts,
  SUM(CASE WHEN saved = 1 THEN 1 ELSE 0 END) AS saved_attempts,
  CAST(100.0 * SUM(CASE WHEN cheated = 1 THEN 1 ELSE 0 END) / NULLIF(COUNT(*),0) AS DECIMAL(5,2)) AS cheated_rate_pct
FROM dbo.quiz_attempts;

-- Saved results count (only >=70% and not-cheated)
SELECT COUNT(*) AS total_saved_results FROM dbo.quiz_results;
-- with views
SELECT
  us.user_id,
  us.username,
  us.created_at,
  us.attempts,
  us.saved_attempts,
  us.cheated_attempts,
  us.best_percentage,
  CAST(AVG(CASE WHEN a.cheated = 0 AND a.percentage IS NOT NULL THEN CAST(a.percentage AS float) END) AS DECIMAL(5,2)) AS avg_percentage
FROM dbo.vw_user_summary AS us
LEFT JOIN dbo.quiz_attempts AS a
  ON a.user_id = us.user_id
GROUP BY
  us.user_id, us.username, us.created_at, us.attempts, us.saved_attempts, us.cheated_attempts, us.best_percentage
ORDER BY us.attempts DESC, avg_percentage DESC;
-- without views
SELECT
  u.id AS user_id,
  u.username,
  u.created_at,
  COUNT(a.id) AS attempts,
  SUM(CASE WHEN a.cheated = 1 THEN 1 ELSE 0 END) AS cheated_attempts,
  SUM(CASE WHEN a.saved   = 1 THEN 1 ELSE 0 END) AS saved_attempts,
  COALESCE(MAX(a.percentage), 0) AS best_percentage,
  CAST(AVG(CASE WHEN a.cheated = 0 AND a.percentage IS NOT NULL THEN CAST(a.percentage AS float) END) AS DECIMAL(5,2)) AS avg_percentage
FROM dbo.users u
LEFT JOIN dbo.quiz_attempts a ON a.user_id = u.id
GROUP BY u.id, u.username, u.created_at
ORDER BY attempts DESC, avg_percentage DESC;
-- Composite leaderboard: 70% avg quality + 30% volume (attempts capped @50)
SELECT TOP 10 *
FROM dbo.vw_leaderboard_composite
ORDER BY rank_score DESC, avg_pct DESC, best_pct DESC, attempts DESC;
-- Latest 200 attempts across platform
SELECT TOP 200
  id, username, difficulty, started_at, submitted_at, score, percentage, saved, cheated, time_taken, time_left
FROM dbo.vw_attempt_full
ORDER BY started_at DESC;
-- Replace 'faizannyasinn' with username you want
SELECT TOP 50
  id, username, difficulty, started_at, submitted_at, score, percentage, saved, cheated
FROM dbo.vw_attempt_full
WHERE username = 'faizannyasinn'
ORDER BY started_at DESC;
-- From attempts (excluding cheated)
SELECT * FROM dbo.vw_difficulty_stats_attempts ORDER BY difficulty;

-- From saved results (>=70%)
SELECT * FROM dbo.vw_difficulty_stats_results ORDER BY difficulty;
-- Hardest questions first (lowest correct_rate)
SELECT TOP 20 question_id, total, correct, correct_rate
FROM dbo.vw_answer_stats
ORDER BY correct_rate ASC, total DESC;
-- Attempts per day (last recent days at top)
SELECT
  CAST(started_at AS date) AS [day],
  COUNT(*) AS attempts,
  SUM(CASE WHEN saved = 1 THEN 1 ELSE 0 END) AS saved,
  SUM(CASE WHEN cheated = 1 THEN 1 ELSE 0 END) AS cheated
FROM dbo.quiz_attempts
GROUP BY CAST(started_at AS date)
ORDER BY [day] DESC;

-- New users per day
SELECT
  CAST(created_at AS date) AS [day],
  COUNT(*) AS new_users
FROM dbo.users
GROUP BY CAST(created_at AS date)
ORDER BY [day] DESC;
BEGIN TRAN;

DELETE FROM dbo.users;  -- ON DELETE CASCADE: attempts + results delete, aur attempts se answers bhi delete

COMMIT TRAN;
USE [Quizi];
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
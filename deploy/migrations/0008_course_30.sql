CREATE TABLE IF NOT EXISTS study_progress_30 (
  day INTEGER PRIMARY KEY CHECK(day BETWEEN 1 AND 30),
  server_ts TEXT NOT NULL,
  completed_at TEXT,
  payload TEXT NOT NULL,
  accuracy REAL,
  self_reported INTEGER NOT NULL DEFAULT 1
);

ALTER TABLE course_accounts ADD COLUMN days_30 TEXT NOT NULL DEFAULT '[]';
ALTER TABLE course_accounts ADD COLUMN last_day_30 INTEGER NOT NULL DEFAULT 0;
ALTER TABLE course_accounts ADD COLUMN opened_at_30 INTEGER NOT NULL DEFAULT 0;

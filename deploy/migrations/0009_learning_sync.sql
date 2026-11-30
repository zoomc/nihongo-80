ALTER TABLE course_accounts ADD COLUMN learning_revision INTEGER NOT NULL DEFAULT 0;

CREATE TABLE course_learning (
  account TEXT NOT NULL REFERENCES course_accounts(id) ON DELETE CASCADE,
  item TEXT NOT NULL,
  stamp TEXT NOT NULL,
  value TEXT NOT NULL,
  revision INTEGER NOT NULL,
  PRIMARY KEY (account, item)
);

CREATE INDEX course_learning_changes ON course_learning(account, revision);

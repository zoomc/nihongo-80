CREATE TABLE course_bookmarks (
  digest TEXT PRIMARY KEY NOT NULL,
  account TEXT NOT NULL UNIQUE REFERENCES course_accounts(id) ON DELETE CASCADE
);

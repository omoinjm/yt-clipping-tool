-- Prompt-driven generated videos are separate from source clips so the existing
-- YouTube clipping workflow and its publishing semantics remain unchanged.
CREATE TABLE generated_videos (
  id              TEXT PRIMARY KEY,
  brief           TEXT NOT NULL,
  template        TEXT NOT NULL,
  duration        REAL NOT NULL,
  voice           TEXT NOT NULL DEFAULT 'Joanna',
  stage           TEXT NOT NULL DEFAULT 'queued',
  storyboard      TEXT,
  storyboard_hash TEXT,
  audio_key       TEXT,
  video_key       TEXT,
  thumb_key       TEXT,
  error           TEXT,
  batch_job_id    TEXT,
  created_at      TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE generated_assets (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  video_id    TEXT NOT NULL REFERENCES generated_videos(id) ON DELETE CASCADE,
  key         TEXT NOT NULL,
  filename    TEXT NOT NULL,
  content_type TEXT NOT NULL,
  size        INTEGER NOT NULL,
  created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX generated_assets_video ON generated_assets(video_id);

CREATE TABLE generated_messages (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  video_id    TEXT NOT NULL REFERENCES generated_videos(id) ON DELETE CASCADE,
  role        TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
  content     TEXT NOT NULL,
  storyboard  TEXT,
  created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX generated_messages_video ON generated_messages(video_id, id);

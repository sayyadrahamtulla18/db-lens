-- Add task_key, progress percentage, and duration_ms to user_notifications
ALTER TABLE user_notifications ADD COLUMN IF NOT EXISTS task_key VARCHAR(120);
ALTER TABLE user_notifications ADD COLUMN IF NOT EXISTS progress INTEGER NOT NULL DEFAULT 100;
ALTER TABLE user_notifications ADD COLUMN IF NOT EXISTS duration_ms DOUBLE PRECISION;
CREATE INDEX IF NOT EXISTS idx_user_notifications_task_key ON user_notifications(task_key);

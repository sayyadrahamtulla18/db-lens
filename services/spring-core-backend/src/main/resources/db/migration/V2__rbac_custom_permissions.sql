-- Add per-user custom permissions and project-scoped access columns
ALTER TABLE users ADD COLUMN IF NOT EXISTS custom_permissions TEXT;
ALTER TABLE users ADD COLUMN IF NOT EXISTS allowed_project_ids TEXT;

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Security & Auth
JWT_SECRET = os.getenv("DBLENS_JWT_SECRET", "dblens-super-secret-key-prod-2026")
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24 * 7  # 7 days

# Primary PostgreSQL Datastore (shared with Spring Boot Core Backend)
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://dblens:dblens_secure_pass@localhost:5433/dblens",
)

# Exports Directory
EXPORTS_DIR = Path(os.getenv("DBLENS_EXPORTS_DIR", str(BASE_DIR / "exports")))
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

# Default Demo Credentials & Optional Sample Seeding
DEFAULT_ADMIN_USER = os.getenv("DBLENS_ADMIN_USER", "admin")
DEFAULT_ADMIN_EMAIL = os.getenv("DBLENS_ADMIN_EMAIL", "admin@dblens.io")
DEFAULT_ADMIN_PASSWORD = os.getenv("DBLENS_ADMIN_PASSWORD", "admin123")
SEED_SAMPLE_DATA = os.getenv("DBLENS_SEED_SAMPLE_DATA", "false").strip().lower() in ("1", "true", "yes")

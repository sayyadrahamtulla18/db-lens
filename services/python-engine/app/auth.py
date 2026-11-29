import bcrypt
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.config import JWT_SECRET, JWT_ALGORITHM, JWT_EXPIRATION_HOURS
from app.database import get_db
from app.redis_client import get_redis_client

security = HTTPBearer(auto_error=False)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        pwd_bytes = plain_password.encode("utf-8")[:72]
        hash_bytes = hashed_password.encode("utf-8")
        return bcrypt.checkpw(pwd_bytes, hash_bytes)
    except Exception:
        return False


def get_password_hash(password: str) -> str:
    pwd_bytes = password.encode("utf-8")[:72]
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pwd_bytes, salt).decode("utf-8")


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(hours=JWT_EXPIRATION_HOURS))
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.PyJWTError:
        return None


def _is_token_blacklisted(payload: Dict[str, Any]) -> bool:
    """Checks Spring Boot's shared Redis JWT blacklist (jti and per-user revocation timestamp)."""
    redis_client = get_redis_client()
    if redis_client is None:
        return False
    try:
        jti = payload.get("jti")
        if jti and redis_client.exists(f"auth:jwt_blacklist:{jti}"):
            return True
        sub = payload.get("sub")
        if sub is not None:
            revoked_raw = redis_client.get(f"auth:user_revoked_at:{sub}")
            if revoked_raw is not None:
                revoked_ms = int(revoked_raw)
                iat_ms = payload.get("iat_ms")
                if iat_ms is None and payload.get("iat") is not None:
                    iat_ms = int(payload["iat"]) * 1000
                if iat_ms is not None and int(iat_ms) <= revoked_ms:
                    return True
    except Exception:
        return False
    return False


def get_current_user(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)) -> Dict[str, Any]:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = credentials.credentials
    payload = decode_access_token(token)
    if not payload or "sub" not in payload or _is_token_blacklisted(payload):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = int(payload["sub"])
    # Trust Spring Boot-issued JWT claims directly (with role) without requiring a local SQLite user row
    if payload.get("username") and payload.get("role"):
        return {
            "id": user_id,
            "username": payload["username"],
            "email": payload.get("email", ""),
            "role": payload["role"],
        }

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, username, email, role, created_at FROM users WHERE id = %s", (user_id,))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found",
                headers={"WWW-Authenticate": "Bearer"},
            )
        user_dict = dict(row)
        if not user_dict.get("role"):
            user_dict["role"] = "admin" if user_dict["id"] == 1 else "user"
        return user_dict


def get_optional_current_user(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)) -> Optional[Dict[str, Any]]:
    if not credentials or not credentials.credentials:
        # Fallback to default admin for seamless developer usage if no token provided
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, username, email, role, created_at FROM users WHERE id = 1")
            row = cursor.fetchone()
            if row:
                u = dict(row)
                if not u.get("role"):
                    u["role"] = "admin"
                return u
            return None
    # If a Bearer token IS provided, enforce validation & Redis blacklist revocation strictly.
    return get_current_user(credentials)


def require_admin(current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    if current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrative privileges required to access this resource"
        )
    return current_user

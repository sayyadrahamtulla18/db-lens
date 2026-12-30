import bcrypt
import json
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any, List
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
    # Trust Spring Boot-issued JWT claims directly (with role), loading custom RBAC metadata if needed
    if payload.get("username") and payload.get("role"):
        role = str(payload["role"]).lower()
        custom_permissions: List[str] = []
        allowed_project_ids: List[int] = []
        if role in ("custom", "project_viewer"):
            try:
                with get_db() as conn:
                    cursor = conn.cursor()
                    cursor.execute(
                        "SELECT custom_permissions, allowed_project_ids FROM users WHERE id = %s",
                        (user_id,),
                    )
                    meta = cursor.fetchone()
                    if meta:
                        custom_permissions = _parse_json_list(meta.get("custom_permissions"))
                        allowed_project_ids = [int(x) for x in _parse_json_list(meta.get("allowed_project_ids"))]
            except Exception:
                pass
        return {
            "id": user_id,
            "username": payload["username"],
            "email": payload.get("email", ""),
            "role": role,
            "custom_permissions": custom_permissions,
            "allowed_project_ids": allowed_project_ids,
        }

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, username, email, role, custom_permissions, allowed_project_ids, created_at FROM users WHERE id = %s",
            (user_id,),
        )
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
        user_dict["custom_permissions"] = _parse_json_list(user_dict.get("custom_permissions"))
        user_dict["allowed_project_ids"] = [int(x) for x in _parse_json_list(user_dict.get("allowed_project_ids"))]
        return user_dict


def _parse_json_list(raw: Any) -> List[Any]:
    if not raw:
        return []
    if isinstance(raw, list):
        return raw
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except Exception:
        return []


ROLE_PERMISSIONS = {
    "admin": {"*"},
    "engineer": {"dashboard", "wizard", "dumps", "dump_import", "comparison", "execution", "reports_export"},
    "analyst": {"dashboard", "comparison", "reports_export"},
    "auditor": {"dashboard", "comparison", "execution_history"},
    "project_viewer": {"dashboard", "comparison"},
    "user": {"dashboard", "wizard", "dumps", "dump_import", "comparison", "execution", "reports_export"},
}


def has_permission(user: Optional[Dict[str, Any]], perm: str) -> bool:
    if not user:
        return True
    role = (user.get("role") or "user").lower()
    if role == "admin":
        return True
    if role == "custom":
        return perm in (user.get("custom_permissions") or [])
    allowed = ROLE_PERMISSIONS.get(role, set())
    return "*" in allowed or perm in allowed


def get_allowed_project_ids(user: Optional[Dict[str, Any]]) -> Optional[List[int]]:
    """
    Returns a list of allowed project IDs when the user is project-scoped
    (project_viewer, or custom with non-empty allowed_project_ids), else None.
    """
    if not user:
        return None
    role = (user.get("role") or "user").lower()
    ids = user.get("allowed_project_ids") or []
    if role == "project_viewer":
        return [int(x) for x in ids]
    if role == "custom" and len(ids) > 0:
        return [int(x) for x in ids]
    return None


PROJECT_ROLE_PERMISSIONS = {
    "owner": [
        "diff_view", "run_scan", "export_reports", "dump_create", "dump_import",
        "migration_dry_run", "migration_execute", "audit_history",
        "manage_members", "chat", "file_share", "delete_project",
    ],
    "engineer": [
        "diff_view", "run_scan", "export_reports", "dump_create", "dump_import",
        "migration_dry_run", "migration_execute", "audit_history",
        "chat", "file_share",
    ],
    "analyst": ["diff_view", "export_reports", "chat"],
    "auditor": ["diff_view", "audit_history", "chat"],
    "viewer": ["diff_view", "chat"],
}


def get_project_access(user: Optional[Dict[str, Any]], project_id: int) -> Optional[Dict[str, Any]]:
    """
    Resolve a user's role and permissions on a specific project.
    Global admins and the project creator get full 'owner' permissions.
    """
    if not user:
        return {"role": "owner", "permissions": list(PROJECT_ROLE_PERMISSIONS["owner"])}

    if (user.get("role") or "").lower() == "admin":
        return {"role": "owner", "permissions": list(PROJECT_ROLE_PERMISSIONS["owner"])}

    user_id = int(user["id"])
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT user_id FROM projects WHERE id = %s", (project_id,))
        proj = cursor.fetchone()
        if not proj:
            return None
        if int(proj["user_id"]) == user_id:
            return {"role": "owner", "permissions": list(PROJECT_ROLE_PERMISSIONS["owner"])}

        cursor.execute(
            "SELECT project_role, permissions FROM project_members WHERE project_id = %s AND user_id = %s",
            (project_id, user_id),
        )
        member = cursor.fetchone()
        if not member:
            return None
        p_role = (member["project_role"] or "viewer").lower()
        if p_role == "custom":
            perms = [str(p) for p in _parse_json_list(member.get("permissions"))]
        else:
            perms = list(PROJECT_ROLE_PERMISSIONS.get(p_role, PROJECT_ROLE_PERMISSIONS["viewer"]))
        return {"role": p_role, "permissions": perms}


def require_project_permission(user: Optional[Dict[str, Any]], project_id: int, permission: str) -> Dict[str, Any]:
    access = get_project_access(user, project_id)
    if not access:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this project.",
        )
    if permission not in access["permissions"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Missing project permission: {permission}",
        )
    return access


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

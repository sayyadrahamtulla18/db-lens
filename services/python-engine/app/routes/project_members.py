import json
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.auth import (
    PROJECT_ROLE_PERMISSIONS,
    get_optional_current_user,
    get_project_access,
    require_project_permission,
    _parse_json_list,
)
from app.database import get_db
from app.routes.notifications import notify_user_invite

router = APIRouter(prefix="/api/projects/{project_id}/members", tags=["Project Members & RBAC"])

VALID_PROJECT_ROLES = {"owner", "engineer", "analyst", "auditor", "viewer", "custom"}


class ProjectMemberInviteRequest(BaseModel):
    user_id: Optional[int] = None
    username_or_email: Optional[str] = None
    project_role: str = Field(default="viewer")
    permissions: Optional[List[str]] = None


class ProjectMemberUpdateRequest(BaseModel):
    project_role: str
    permissions: Optional[List[str]] = None


def _row_to_member(r) -> dict:
    p_role = (r["project_role"] or "viewer").lower()
    perms = (
        [str(p) for p in _parse_json_list(r.get("permissions"))]
        if p_role == "custom"
        else list(PROJECT_ROLE_PERMISSIONS.get(p_role, PROJECT_ROLE_PERMISSIONS["viewer"]))
    )
    ca = r["created_at"]
    return {
        "id": r["id"],
        "project_id": r["project_id"],
        "user_id": r["user_id"],
        "username": r["username"],
        "email": r["email"],
        "display_name": r.get("display_name"),
        "avatar_url": r.get("avatar_url"),
        "project_role": p_role,
        "permissions": perms,
        "created_at": ca.isoformat() if hasattr(ca, "isoformat") else str(ca),
    }


@router.get("")
def list_project_members(project_id: int, current_user: dict = Depends(get_optional_current_user)):
    access = get_project_access(current_user, project_id)
    if not access:
        raise HTTPException(status_code=403, detail="You do not have access to this project.")

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT pm.id, pm.project_id, pm.user_id, pm.project_role, pm.permissions, pm.created_at,
                   u.username, u.email, u.display_name, u.avatar_url
            FROM project_members pm
            JOIN users u ON u.id = pm.user_id
            WHERE pm.project_id = %s
            ORDER BY pm.id ASC
        """, (project_id,))
        rows = cursor.fetchall()

        # Ensure project creator appears if not explicitly in project_members yet
        cursor.execute("""
            SELECT p.user_id, p.created_at, u.username, u.email, u.display_name, u.avatar_url
            FROM projects p
            JOIN users u ON u.id = p.user_id
            WHERE p.id = %s
        """, (project_id,))
        owner = cursor.fetchone()

    members = [_row_to_member(r) for r in rows]
    if owner and not any(m["user_id"] == owner["user_id"] for m in members):
        ca = owner["created_at"]
        members.insert(0, {
            "id": 0,
            "project_id": project_id,
            "user_id": owner["user_id"],
            "username": owner["username"],
            "email": owner["email"],
            "display_name": owner.get("display_name"),
            "avatar_url": owner.get("avatar_url"),
            "project_role": "owner",
            "permissions": list(PROJECT_ROLE_PERMISSIONS["owner"]),
            "created_at": ca.isoformat() if hasattr(ca, "isoformat") else str(ca),
        })
    return members


@router.post("", status_code=status.HTTP_201_CREATED)
def invite_project_member(
    project_id: int,
    req: ProjectMemberInviteRequest,
    current_user: dict = Depends(get_optional_current_user),
):
    require_project_permission(current_user, project_id, "manage_members")
    p_role = req.project_role.strip().lower()
    if p_role not in VALID_PROJECT_ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid project_role: {req.project_role}")

    inviter_id = current_user["id"] if current_user else 1
    perms_json = json.dumps(req.permissions or []) if p_role == "custom" else None

    with get_db() as conn:
        cursor = conn.cursor()
        if req.user_id is not None:
            cursor.execute("SELECT id FROM users WHERE id = %s", (req.user_id,))
        elif req.username_or_email and req.username_or_email.strip():
            ident = req.username_or_email.strip()
            cursor.execute(
                "SELECT id FROM users WHERE LOWER(username) = LOWER(%s) OR LOWER(email) = LOWER(%s)",
                (ident, ident),
            )
        else:
            raise HTTPException(status_code=400, detail="Provide user_id or username_or_email.")

        target_user = cursor.fetchone()
        if not target_user:
            raise HTTPException(status_code=404, detail="Target user not found.")

        target_uid = target_user["id"]
        cursor.execute("""
            INSERT INTO project_members (project_id, user_id, project_role, permissions, invited_by)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (project_id, user_id)
            DO UPDATE SET project_role = EXCLUDED.project_role,
                          permissions = EXCLUDED.permissions
            RETURNING id
        """, (project_id, target_uid, p_role, perms_json, inviter_id))
        cursor.execute("""
            SELECT pm.id, pm.project_id, pm.user_id, pm.project_role, pm.permissions, pm.created_at,
                   u.username, u.email, u.display_name, u.avatar_url
            FROM project_members pm
            JOIN users u ON u.id = pm.user_id
            WHERE pm.project_id = %s AND pm.user_id = %s
        """, (project_id, target_uid))
        row = cursor.fetchone()
        cursor.execute("SELECT name FROM projects WHERE id = %s", (project_id,))
        proj_row = cursor.fetchone()

    inviter_name = current_user.get("username", "Admin") if current_user else "Admin"
    notify_user_invite(
        user_id=int(target_uid),
        project_id=project_id,
        project_name=proj_row["name"] if proj_row else f"Project #{project_id}",
        inviter_name=inviter_name,
        project_role=p_role,
    )
    return _row_to_member(row)


@router.put("/{user_id}")
def update_project_member(
    project_id: int,
    user_id: int,
    req: ProjectMemberUpdateRequest,
    current_user: dict = Depends(get_optional_current_user),
):
    require_project_permission(current_user, project_id, "manage_members")
    p_role = req.project_role.strip().lower()
    if p_role not in VALID_PROJECT_ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid project_role: {req.project_role}")

    perms_json = json.dumps(req.permissions or []) if p_role == "custom" else None
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE project_members
            SET project_role = %s, permissions = %s
            WHERE project_id = %s AND user_id = %s
            RETURNING id
        """, (p_role, perms_json, project_id, user_id))
        updated = cursor.fetchone()
        if not updated:
            raise HTTPException(status_code=404, detail="Project member not found.")
        cursor.execute("""
            SELECT pm.id, pm.project_id, pm.user_id, pm.project_role, pm.permissions, pm.created_at,
                   u.username, u.email, u.display_name, u.avatar_url
            FROM project_members pm
            JOIN users u ON u.id = pm.user_id
            WHERE pm.project_id = %s AND pm.user_id = %s
        """, (project_id, user_id))
        row = cursor.fetchone()

    return _row_to_member(row)


@router.delete("/{user_id}")
def remove_project_member(
    project_id: int,
    user_id: int,
    current_user: dict = Depends(get_optional_current_user),
):
    require_project_permission(current_user, project_id, "manage_members")
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT user_id FROM projects WHERE id = %s", (project_id,))
        proj = cursor.fetchone()
        if proj and int(proj["user_id"]) == int(user_id):
            raise HTTPException(status_code=400, detail="Cannot remove the project creator.")
        cursor.execute(
            "DELETE FROM project_members WHERE project_id = %s AND user_id = %s RETURNING id",
            (project_id, user_id),
        )
        deleted = cursor.fetchone()
        if not deleted:
            raise HTTPException(status_code=404, detail="Project member not found.")
    return {"success": True, "user_id": user_id}

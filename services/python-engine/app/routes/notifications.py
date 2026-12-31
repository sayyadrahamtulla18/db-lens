import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from app.auth import get_current_user
from app.database import get_db

logger = logging.getLogger("dblens.notifications")

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


def notify_project_members(
    project_id: Optional[int],
    title: str,
    message: str,
    status: str = "completed",
    kind: str = "project_event",
    route: Optional[str] = None,
    task_key: Optional[str] = None,
    progress: int = 100,
    duration_ms: Optional[float] = None,
    user_id: Optional[int] = None,
) -> None:
    """
    Send or update a notification for ALL members of a project (including the
    project creator and the person who initiated the action), or for `user_id`
    when `project_id` is None (standalone tasks).
    When task_key is provided, updates existing rows for that task in-place so
    the UI progress bar transitions smoothly from 0% -> 100%.
    """
    if not project_id and not user_id:
        return
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            if project_id:
                cursor.execute(
                    """
                    SELECT user_id FROM projects WHERE id = %s
                    UNION
                    SELECT user_id FROM project_members WHERE project_id = %s
                    """,
                    (project_id, project_id),
                )
                member_ids = [r["user_id"] for r in cursor.fetchall()]
                if user_id and user_id not in member_ids:
                    member_ids.append(user_id)
            else:
                member_ids = [int(user_id)]
            for uid in member_ids:
                if task_key:
                    cursor.execute(
                        """
                        UPDATE user_notifications
                        SET title = %s,
                            message = %s,
                            status = %s,
                            progress = %s,
                            duration_ms = %s,
                            route = COALESCE(%s, route),
                            is_read = CASE WHEN %s IN ('completed', 'failed') THEN FALSE ELSE is_read END
                        WHERE user_id = %s AND task_key = %s
                        RETURNING id
                        """,
                        (title, message, status, progress, duration_ms, route, status, uid, task_key),
                    )
                    if cursor.fetchone():
                        continue
                cursor.execute(
                    """
                    INSERT INTO user_notifications (
                        user_id, project_id, kind, title, message, status,
                        task_key, progress, duration_ms, route
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (uid, project_id, kind, title, message, status, task_key, progress, duration_ms, route),
                )
    except Exception as e:
        logger.warning(f"Failed to notify project members: {e}")


def notify_user_invite(
    user_id: int,
    project_id: int,
    project_name: str,
    inviter_name: str,
    project_role: str,
) -> None:
    """Create a project_invite notification for an invited user."""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO user_notifications (user_id, project_id, kind, title, message, status, route)
                VALUES (%s, %s, 'project_invite', %s, %s, 'pending', '/dashboard')
                """,
                (
                    user_id,
                    project_id,
                    f"Project Invite: {project_name}",
                    f"{inviter_name} invited you to join \"{project_name}\" as {project_role.upper()}.",
                ),
            )
    except Exception as e:
        logger.warning(f"Failed to notify user invite: {e}")


@router.get("")
def list_my_notifications(limit: int = 50, current_user: dict = Depends(get_current_user)):
    my_id = int(current_user["id"])
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, user_id, project_id, kind, title, message, status,
                   progress, duration_ms, is_read, route, created_at
            FROM user_notifications
            WHERE user_id = %s
            ORDER BY id DESC
            LIMIT %s
            """,
            (my_id, min(max(limit, 1), 100)),
        )
        rows = cursor.fetchall()

    items = []
    for r in rows:
        ca = r["created_at"]
        items.append({
            "id": r["id"],
            "project_id": r["project_id"],
            "kind": r["kind"],
            "title": r["title"],
            "message": r["message"],
            "status": r["status"],
            "progress": r.get("progress") if r.get("progress") is not None else 100,
            "duration_ms": r.get("duration_ms"),
            "is_read": bool(r["is_read"]),
            "route": r["route"],
            "created_at": ca.isoformat() if hasattr(ca, "isoformat") else str(ca),
        })
    return items


@router.post("/{notif_id}/read")
def mark_notification_read(notif_id: int, current_user: dict = Depends(get_current_user)):
    my_id = int(current_user["id"])
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE user_notifications SET is_read = TRUE WHERE id = %s AND user_id = %s",
            (notif_id, my_id),
        )
    return {"success": True}


@router.post("/read-all")
def mark_all_read(
    kind: Optional[str] = None,
    current_user: dict = Depends(get_current_user),
):
    my_id = int(current_user["id"])
    with get_db() as conn:
        cursor = conn.cursor()
        if kind:
            cursor.execute(
                "UPDATE user_notifications SET is_read = TRUE WHERE user_id = %s AND kind = %s",
                (my_id, kind),
            )
        else:
            cursor.execute(
                "UPDATE user_notifications SET is_read = TRUE WHERE user_id = %s",
                (my_id,),
            )
    return {"success": True}


@router.post("/{notif_id}/respond")
def respond_to_invite(
    notif_id: int,
    action: str = "accept",
    current_user: dict = Depends(get_current_user),
):
    """Accept or decline a project_invite notification."""
    my_id = int(current_user["id"])
    act = action.strip().lower()
    if act not in ("accept", "decline"):
        raise HTTPException(status_code=400, detail="action must be 'accept' or 'decline'")

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, project_id, kind FROM user_notifications WHERE id = %s AND user_id = %s",
            (notif_id, my_id),
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Notification not found")

        new_status = "accepted" if act == "accept" else "declined"
        cursor.execute(
            "UPDATE user_notifications SET status = %s, is_read = TRUE WHERE id = %s",
            (new_status, notif_id),
        )
        if act == "decline" and row["project_id"]:
            cursor.execute(
                "DELETE FROM project_members WHERE project_id = %s AND user_id = %s",
                (row["project_id"], my_id),
            )

    return {"success": True, "status": new_status}


@router.delete("/{notif_id}")
def delete_notification(notif_id: int, current_user: dict = Depends(get_current_user)):
    my_id = int(current_user["id"])
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM user_notifications WHERE id = %s AND user_id = %s",
            (notif_id, my_id),
        )
    return {"success": True, "id": notif_id}

import os
import uuid
import logging
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse

from app.auth import get_current_user, get_project_access, require_project_permission
from app.database import get_db

logger = logging.getLogger("dblens.chat")

router = APIRouter(tags=["Team & Direct Chat"])

CHAT_UPLOAD_DIR = Path(os.getenv("DBLENS_CHAT_UPLOADS_DIR", "/tmp/dblens_uploads/chat"))
CHAT_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
MAX_ATTACHMENT_BYTES = 25 * 1024 * 1024  # 25 MB


def record_project_event(project_id: Optional[int], user_id: Optional[int], body: str) -> None:
    """Insert an automatic system_event message into a project's activity/chat feed."""
    if not project_id:
        return
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO project_messages (project_id, sender_id, message_type, body)
                VALUES (%s, %s, 'system_event', %s)
                """,
                (project_id, user_id, body),
            )
    except Exception as e:
        logger.warning(f"Failed to record project activity event: {e}")


def _serialize_project_msg(r) -> dict:
    ca = r["created_at"]
    return {
        "id": r["id"],
        "project_id": r["project_id"],
        "sender_id": r["sender_id"],
        "sender_username": r.get("username") or "System",
        "sender_display_name": r.get("display_name"),
        "sender_avatar_url": r.get("avatar_url"),
        "message_type": r["message_type"],
        "body": r["body"] or "",
        "attachment_name": r.get("attachment_name"),
        "attachment_size_bytes": r.get("attachment_size_bytes"),
        "attachment_mime": r.get("attachment_mime"),
        "created_at": ca.isoformat() if hasattr(ca, "isoformat") else str(ca),
    }


def _serialize_direct_msg(r) -> dict:
    ca = r["created_at"]
    return {
        "id": r["id"],
        "sender_id": r["sender_id"],
        "recipient_id": r["recipient_id"],
        "sender_username": r.get("username"),
        "sender_display_name": r.get("display_name"),
        "sender_avatar_url": r.get("avatar_url"),
        "message_type": r["message_type"],
        "body": r["body"] or "",
        "attachment_name": r.get("attachment_name"),
        "attachment_size_bytes": r.get("attachment_size_bytes"),
        "attachment_mime": r.get("attachment_mime"),
        "is_read": bool(r.get("is_read")),
        "created_at": ca.isoformat() if hasattr(ca, "isoformat") else str(ca),
    }


async def _save_attachment(file: UploadFile) -> tuple[str, str, int, str]:
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(data) > MAX_ATTACHMENT_BYTES:
        raise HTTPException(status_code=400, detail="File attachment exceeds 25 MB limit.")

    safe_name = os.path.basename(file.filename or "attachment.bin")
    stored_name = f"{uuid.uuid4().hex}_{safe_name}"
    dest = CHAT_UPLOAD_DIR / stored_name
    dest.write_bytes(data)
    mime = file.content_type or "application/octet-stream"
    return safe_name, str(dest), len(data), mime


# ===========================================================================
# Project Team Chat & File Transfer
# ===========================================================================

@router.get("/api/projects/{project_id}/messages")
def list_project_messages(
    project_id: int,
    limit: int = 80,
    current_user: dict = Depends(get_current_user),
):
    access = get_project_access(current_user, project_id)
    if not access:
        raise HTTPException(status_code=403, detail="You do not have access to this project.")

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT m.*, u.username, u.display_name, u.avatar_url
            FROM project_messages m
            LEFT JOIN users u ON u.id = m.sender_id
            WHERE m.project_id = %s
            ORDER BY m.id DESC
            LIMIT %s
            """,
            (project_id, min(max(limit, 1), 200)),
        )
        rows = cursor.fetchall()

    return [_serialize_project_msg(r) for r in reversed(rows)]


@router.post("/api/projects/{project_id}/messages", status_code=status.HTTP_201_CREATED)
async def send_project_message(
    project_id: int,
    body: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    current_user: dict = Depends(get_current_user),
):
    require_project_permission(current_user, project_id, "chat")
    if file is not None:
        require_project_permission(current_user, project_id, "file_share")

    text = (body or "").strip()
    if not text and file is None:
        raise HTTPException(status_code=400, detail="Provide a message or file attachment.")

    att_name = att_path = att_mime = None
    att_size = None
    msg_type = "text"

    if file is not None:
        att_name, att_path, att_size, att_mime = await _save_attachment(file)
        msg_type = "file"
        if not text:
            text = f"Shared file: {att_name}"

    sender_id = int(current_user["id"])
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO project_messages (
                project_id, sender_id, message_type, body,
                attachment_name, attachment_path, attachment_size_bytes, attachment_mime
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (project_id, sender_id, msg_type, text, att_name, att_path, att_size, att_mime),
        )
        new_id = cursor.fetchone()["id"]
        cursor.execute(
            """
            SELECT m.*, u.username, u.display_name, u.avatar_url
            FROM project_messages m
            LEFT JOIN users u ON u.id = m.sender_id
            WHERE m.id = %s
            """,
            (new_id,),
        )
        row = cursor.fetchone()

    return _serialize_project_msg(row)


@router.get("/api/projects/{project_id}/messages/{msg_id}/download")
def download_project_attachment(
    project_id: int,
    msg_id: int,
    current_user: dict = Depends(get_current_user),
):
    access = get_project_access(current_user, project_id)
    if not access:
        raise HTTPException(status_code=403, detail="You do not have access to this project.")

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT attachment_name, attachment_path, attachment_mime FROM project_messages WHERE id = %s AND project_id = %s",
            (msg_id, project_id),
        )
        row = cursor.fetchone()
    if not row or not row.get("attachment_path") or not os.path.exists(row["attachment_path"]):
        raise HTTPException(status_code=404, detail="Attachment not found")

    return FileResponse(
        path=row["attachment_path"],
        filename=row["attachment_name"] or "attachment",
        media_type=row.get("attachment_mime") or "application/octet-stream",
    )


# ===========================================================================
# Individual 1-on-1 Direct Chat & File Transfer
# ===========================================================================

@router.get("/api/chat/conversations")
def list_direct_conversations(current_user: dict = Depends(get_current_user)):
    my_id = int(current_user["id"])
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT
                u.id AS user_id,
                u.username,
                u.email,
                u.display_name,
                u.avatar_url,
                COALESCE(unread.cnt, 0) AS unread_count,
                last_m.body AS last_message,
                last_m.created_at AS last_at
            FROM users u
            LEFT JOIN (
                SELECT sender_id, COUNT(*) AS cnt
                FROM direct_messages
                WHERE recipient_id = %s AND is_read = FALSE
                GROUP BY sender_id
            ) unread ON unread.sender_id = u.id
            LEFT JOIN LATERAL (
                SELECT body, created_at
                FROM direct_messages dm
                WHERE (dm.sender_id = %s AND dm.recipient_id = u.id)
                   OR (dm.sender_id = u.id AND dm.recipient_id = %s)
                ORDER BY dm.id DESC
                LIMIT 1
            ) last_m ON TRUE
            WHERE u.id <> %s
            ORDER BY last_m.created_at DESC NULLS LAST, u.username ASC
            """,
            (my_id, my_id, my_id, my_id),
        )
        rows = cursor.fetchall()

    conversations = []
    total_unread = 0
    for r in rows:
        uc = int(r["unread_count"] or 0)
        total_unread += uc
        la = r["last_at"]
        conversations.append({
            "user_id": r["user_id"],
            "username": r["username"],
            "email": r["email"],
            "display_name": r.get("display_name"),
            "avatar_url": r.get("avatar_url"),
            "unread_count": uc,
            "last_message": r.get("last_message"),
            "last_at": la.isoformat() if hasattr(la, "isoformat") else la,
        })
    return {"total_unread": total_unread, "conversations": conversations}


@router.get("/api/chat/direct/{peer_id}/messages")
def list_direct_messages(
    peer_id: int,
    limit: int = 80,
    current_user: dict = Depends(get_current_user),
):
    my_id = int(current_user["id"])
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE direct_messages SET is_read = TRUE WHERE sender_id = %s AND recipient_id = %s AND is_read = FALSE",
            (peer_id, my_id),
        )
        cursor.execute(
            """
            SELECT m.*, u.username, u.display_name, u.avatar_url
            FROM direct_messages m
            JOIN users u ON u.id = m.sender_id
            WHERE (m.sender_id = %s AND m.recipient_id = %s)
               OR (m.sender_id = %s AND m.recipient_id = %s)
            ORDER BY m.id DESC
            LIMIT %s
            """,
            (my_id, peer_id, peer_id, my_id, min(max(limit, 1), 200)),
        )
        rows = cursor.fetchall()

    return [_serialize_direct_msg(r) for r in reversed(rows)]


@router.post("/api/chat/direct/{peer_id}/messages", status_code=status.HTTP_201_CREATED)
async def send_direct_message(
    peer_id: int,
    body: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    current_user: dict = Depends(get_current_user),
):
    my_id = int(current_user["id"])
    if my_id == peer_id:
        raise HTTPException(status_code=400, detail="Cannot send a direct message to yourself.")

    text = (body or "").strip()
    if not text and file is None:
        raise HTTPException(status_code=400, detail="Provide a message or file attachment.")

    att_name = att_path = att_mime = None
    att_size = None
    msg_type = "text"

    if file is not None:
        att_name, att_path, att_size, att_mime = await _save_attachment(file)
        msg_type = "file"
        if not text:
            text = f"Shared file: {att_name}"

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE id = %s", (peer_id,))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Recipient user not found.")

        cursor.execute(
            """
            INSERT INTO direct_messages (
                sender_id, recipient_id, message_type, body,
                attachment_name, attachment_path, attachment_size_bytes, attachment_mime
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (my_id, peer_id, msg_type, text, att_name, att_path, att_size, att_mime),
        )
        new_id = cursor.fetchone()["id"]
        cursor.execute(
            """
            SELECT m.*, u.username, u.display_name, u.avatar_url
            FROM direct_messages m
            JOIN users u ON u.id = m.sender_id
            WHERE m.id = %s
            """,
            (new_id,),
        )
        row = cursor.fetchone()

    return _serialize_direct_msg(row)


@router.get("/api/chat/direct/messages/{msg_id}/download")
def download_direct_attachment(
    msg_id: int,
    current_user: dict = Depends(get_current_user),
):
    my_id = int(current_user["id"])
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT sender_id, recipient_id, attachment_name, attachment_path, attachment_mime
            FROM direct_messages
            WHERE id = %s
            """,
            (msg_id,),
        )
        row = cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Message not found.")
    if int(row["sender_id"]) != my_id and int(row["recipient_id"]) != my_id:
        raise HTTPException(status_code=403, detail="Access denied.")
    if not row.get("attachment_path") or not os.path.exists(row["attachment_path"]):
        raise HTTPException(status_code=404, detail="Attachment not found.")

    return FileResponse(
        path=row["attachment_path"],
        filename=row["attachment_name"] or "attachment",
        media_type=row.get("attachment_mime") or "application/octet-stream",
    )

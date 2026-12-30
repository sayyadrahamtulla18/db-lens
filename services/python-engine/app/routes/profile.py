import os
import time
import uuid
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.auth import get_current_user
from app.database import get_db

router = APIRouter(prefix="/api/profile", tags=["User Profile & Avatar"])

AVATAR_DIR = Path(os.getenv("DBLENS_AVATARS_DIR", "/tmp/dblens_uploads/avatars"))
AVATAR_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_AVATAR_EXTS = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}
MAX_AVATAR_BYTES = 5 * 1024 * 1024


class ProfileUpdateRequest(BaseModel):
    display_name: Optional[str] = Field(default=None, max_length=100)
    username: Optional[str] = Field(default=None, min_length=3, max_length=50)
    email: Optional[str] = Field(default=None, min_length=5, max_length=255)


@router.get("/me")
def get_my_profile(current_user: dict = Depends(get_current_user)):
    user_id = int(current_user["id"])
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, username, email, role, display_name, avatar_url FROM users WHERE id = %s",
            (user_id,),
        )
        row = cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="User not found")
    return dict(row)


@router.put("/me")
def update_my_profile(req: ProfileUpdateRequest, current_user: dict = Depends(get_current_user)):
    user_id = int(current_user["id"])
    dn = req.display_name.strip() if req.display_name is not None else None
    uname = req.username.strip() if req.username is not None else None
    uemail = req.email.strip() if req.email is not None else None

    if uemail is not None and "@" not in uemail:
        raise HTTPException(status_code=400, detail="Please provide a valid email address.")

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT username, email, display_name FROM users WHERE id = %s",
            (user_id,),
        )
        existing = cursor.fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="User not found")

        new_uname = uname if uname is not None else existing["username"]
        new_email = uemail if uemail is not None else existing["email"]
        new_dn = dn if req.display_name is not None else existing["display_name"]

        cursor.execute(
            """
            SELECT id FROM users
            WHERE (LOWER(username) = LOWER(%s) OR LOWER(email) = LOWER(%s)) AND id <> %s
            """,
            (new_uname, new_email, user_id),
        )
        if cursor.fetchone():
            raise HTTPException(status_code=400, detail="Username or email is already in use by another account.")

        cursor.execute(
            """
            UPDATE users
            SET username = %s, email = %s, display_name = %s
            WHERE id = %s
            RETURNING id, username, email, role, display_name, avatar_url
            """,
            (new_uname, new_email, new_dn, user_id),
        )
        row = cursor.fetchone()
    return dict(row)


@router.post("/me/avatar")
async def upload_my_avatar(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
):
    user_id = int(current_user["id"])
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_AVATAR_EXTS:
        raise HTTPException(status_code=400, detail="Avatar must be a PNG, JPG, WEBP, or GIF image.")

    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded image is empty.")
    if len(data) > MAX_AVATAR_BYTES:
        raise HTTPException(status_code=400, detail="Avatar image must be 5 MB or smaller.")

    # Remove old avatar files for this user
    for old in AVATAR_DIR.glob(f"{user_id}_*"):
        try:
            old.unlink()
        except Exception:
            pass

    filename = f"{user_id}_{uuid.uuid4().hex[:8]}{ext}"
    dest = AVATAR_DIR / filename
    dest.write_bytes(data)

    avatar_url = f"/api/profile/{user_id}/avatar?v={int(time.time())}"
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE users SET avatar_url = %s WHERE id = %s RETURNING id, username, email, role, display_name, avatar_url",
            (avatar_url, user_id),
        )
        row = cursor.fetchone()

    return dict(row)


@router.delete("/me/avatar")
def delete_my_avatar(current_user: dict = Depends(get_current_user)):
    user_id = int(current_user["id"])
    for old in AVATAR_DIR.glob(f"{user_id}_*"):
        try:
            old.unlink()
        except Exception:
            pass
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE users SET avatar_url = NULL WHERE id = %s RETURNING id, username, email, role, display_name, avatar_url",
            (user_id,),
        )
        row = cursor.fetchone()
    return dict(row)


@router.get("/{user_id}/avatar")
def get_user_avatar(user_id: int):
    matches = sorted(AVATAR_DIR.glob(f"{user_id}_*"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not matches:
        raise HTTPException(status_code=404, detail="Avatar not found")
    path = matches[0]
    media_type = ALLOWED_AVATAR_EXTS.get(path.suffix.lower(), "application/octet-stream")
    return FileResponse(path=str(path), media_type=media_type)

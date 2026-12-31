"""
DB-Lens Dump Routes
POST /api/dumps           – Trigger a new SQL dump
GET  /api/dumps           – List all dumps for current user
GET  /api/dumps/{id}      – Get single dump record
GET  /api/dumps/{id}/download – Stream the SQL file for download
DELETE /api/dumps/{id}    – Delete dump record + file
"""
import os
import json
import time
import logging
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks, UploadFile, File, Form
from fastapi.responses import FileResponse
from pydantic import ValidationError
from app.models import (
    DatabaseConfig,
    DumpRequest,
    DumpRecord,
    DumpImportByIdRequest,
    DumpImportResponse,
)
from app.auth import get_optional_current_user
from app.database import get_db
from app.engine.dump_engine import generate_dump, import_sql_dump
from app.routes.notifications import notify_project_members

logger = logging.getLogger("dblens.dumps")

router = APIRouter(prefix="/api/dumps", tags=["DB Dump"])


# ---------------------------------------------------------------------------
# Background task wrapper
# ---------------------------------------------------------------------------
def _run_dump_task(dump_id: int, db_config: dict, dump_type: str, dump_name: str,
                    dump_version: str, selected_tables: Optional[list],
                    include_drop: bool, include_comments: bool,
                    project_id: Optional[int] = None, actor_name: str = "User",
                    master_data_tables: Optional[list] = None,
                    user_id: Optional[int] = None):
    start_ts = time.perf_counter()
    task_key = f"dump:{dump_id}"
    last_reported = {"pct": 15}

    def on_progress(pct: int, step_msg: str) -> None:
        if pct - last_reported["pct"] < 5 and pct < 95:
            return
        last_reported["pct"] = pct
        notify_project_members(
            project_id=project_id,
            user_id=user_id,
            title=f"DB Dump In Progress: {dump_name}",
            message=f"{actor_name} is generating \"{dump_name}\" ({dump_version}) — {step_msg}",
            status="in_progress",
            route="/dumps",
            task_key=task_key,
            progress=pct,
        )

    try:
        notify_project_members(
            project_id=project_id,
            user_id=user_id,
            title=f"DB Dump In Progress: {dump_name}",
            message=f"{actor_name} is generating SQL dump \"{dump_name}\" ({dump_version})...",
            status="in_progress",
            route="/dumps",
            task_key=task_key,
            progress=20,
        )
        result = generate_dump(
            db_config=db_config,
            dump_type=dump_type,
            dump_name=dump_name,
            dump_version=dump_version,
            selected_tables=selected_tables,
            master_data_tables=master_data_tables,
            include_drop=include_drop,
            include_comments=include_comments,
            progress_cb=on_progress,
        )
        duration_ms = round((time.perf_counter() - start_ts) * 1000, 2)
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE db_dumps
                SET file_path=%s, file_size_kb=%s, tables_included=%s, rows_included=%s, status='completed'
                WHERE id=%s
            """, (result["file_path"], result["file_size_kb"],
                  result["tables_included"], result["rows_included"], dump_id))
        notify_project_members(
            project_id=project_id,
            user_id=user_id,
            title=f"DB Dump Completed: {dump_name}",
            message=f"{actor_name} completed SQL dump \"{dump_name}\" ({dump_version}) — {result['tables_included']} tables, {result['rows_included']} rows.",
            status="completed",
            route="/dumps",
            task_key=task_key,
            progress=100,
            duration_ms=duration_ms,
        )
    except Exception as e:
        duration_ms = round((time.perf_counter() - start_ts) * 1000, 2)
        logger.error(f"[Dump Task] id={dump_id} failed: {e}")
        with get_db() as conn:
            conn.cursor().execute("UPDATE db_dumps SET status='failed' WHERE id=%s", (dump_id,))
        notify_project_members(
            project_id=project_id,
            user_id=user_id,
            title=f"DB Dump Failed: {dump_name}",
            message=f"{actor_name}'s SQL dump \"{dump_name}\" failed: {e}",
            status="failed",
            route="/dumps",
            task_key=task_key,
            progress=100,
            duration_ms=duration_ms,
        )


def create_dump_record(user_id: int, req: DumpRequest, db_config: dict, status: str = "pending"):
    """Inserts a db_dumps row and returns the created PostgreSQL row."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO db_dumps (
                project_id, user_id, dump_name, dump_version, dump_type,
                engine, database_name, host, file_path, status
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, '', %s)
            RETURNING *
        """, (
            req.project_id, user_id, req.dump_name, req.dump_version,
            req.dump_type, db_config.get("engine", "unknown"),
            db_config.get("database", ""), db_config.get("host", ""), status,
        ))
        return cursor.fetchone()


# ---------------------------------------------------------------------------
# POST /api/dumps – Kick off a dump
# ---------------------------------------------------------------------------
@router.post("", response_model=DumpRecord, status_code=202)
def create_dump(
    req: DumpRequest,
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(get_optional_current_user)
):
    """
    Initiate a database dump. Returns immediately with status=pending;
    the actual dump runs in the background and the record is updated on completion.
    """
    user_id = current_user["id"] if current_user else 1
    db_config = req.db_config.model_dump(by_alias=True)
    row = create_dump_record(user_id, req, db_config, status="pending")
    dump_id = row["id"]

    actor_name = current_user.get("username", "User") if current_user else "User"
    notify_project_members(
        project_id=req.project_id,
        user_id=user_id,
        title=f"DB Dump Started: {req.dump_name}",
        message=f"{actor_name} started SQL dump \"{req.dump_name}\" ({req.dump_version}).",
        status="started",
        route="/dumps",
        task_key=f"dump:{dump_id}",
        progress=15,
    )

    background_tasks.add_task(
        _run_dump_task,
        dump_id=dump_id,
        db_config=db_config,
        dump_type=req.dump_type,
        dump_name=req.dump_name,
        dump_version=req.dump_version,
        selected_tables=req.selected_tables,
        master_data_tables=req.master_data_tables,
        include_drop=req.include_drop_statements,
        include_comments=req.include_comments,
        project_id=req.project_id,
        actor_name=actor_name,
        user_id=user_id,
    )

    return _row_to_dump(row)


# ---------------------------------------------------------------------------
# GET /api/dumps – List dumps
# ---------------------------------------------------------------------------
@router.get("", response_model=List[DumpRecord])
def list_dumps(
    project_id: Optional[int] = None,
    current_user: dict = Depends(get_optional_current_user)
):
    user_id = current_user["id"] if current_user else 1
    with get_db() as conn:
        cursor = conn.cursor()
        if project_id is not None:
            cursor.execute(
                "SELECT * FROM db_dumps WHERE user_id=%s AND project_id=%s ORDER BY id DESC",
                (user_id, project_id)
            )
        else:
            cursor.execute(
                "SELECT * FROM db_dumps WHERE user_id=%s ORDER BY id DESC",
                (user_id,)
            )
        rows = cursor.fetchall()
    return [_row_to_dump(r) for r in rows]


# ---------------------------------------------------------------------------
# GET /api/dumps/{id} – Single dump metadata
# ---------------------------------------------------------------------------
@router.get("/{id}", response_model=DumpRecord)
def get_dump(id: int, current_user: dict = Depends(get_optional_current_user)):
    user_id = current_user["id"] if current_user else 1
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM db_dumps WHERE id=%s AND user_id=%s", (id, user_id))
        row = cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Dump not found")
    return _row_to_dump(row)


# ---------------------------------------------------------------------------
# GET /api/dumps/{id}/download – Stream SQL file
# ---------------------------------------------------------------------------
@router.get("/{id}/download")
def download_dump(id: int, current_user: dict = Depends(get_optional_current_user)):
    user_id = current_user["id"] if current_user else 1
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM db_dumps WHERE id=%s AND user_id=%s", (id, user_id))
        row = cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Dump not found")

    file_path = row["file_path"]
    if not file_path or not os.path.exists(file_path):
        if row["status"] == "pending":
            raise HTTPException(status_code=202, detail="Dump is still being generated. Try again shortly.")
        raise HTTPException(status_code=404, detail="Dump file not found on disk")

    filename = os.path.basename(file_path)
    return FileResponse(
        path=file_path,
        filename=filename,
        media_type="application/sql",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )


# ---------------------------------------------------------------------------
# DELETE /api/dumps/{id}
# ---------------------------------------------------------------------------
@router.delete("/{id}")
def delete_dump(id: int, current_user: dict = Depends(get_optional_current_user)):
    user_id = current_user["id"] if current_user else 1
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM db_dumps WHERE id=%s AND user_id=%s", (id, user_id))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Dump not found")

        # Remove file from disk
        fp = row["file_path"]
        if fp and os.path.exists(fp):
            try:
                os.remove(fp)
            except Exception as e:
                logger.warning(f"Could not delete dump file {fp}: {e}")

        cursor.execute("DELETE FROM db_dumps WHERE id=%s AND user_id=%s", (id, user_id))
    return {"success": True, "message": f"Dump #{id} deleted"}


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------
def _row_to_dump(r) -> dict:
    ca = r["created_at"]
    return {
        "id": r["id"],
        "project_id": r["project_id"],
        "user_id": r["user_id"],
        "dump_name": r["dump_name"],
        "dump_version": r["dump_version"],
        "dump_type": r["dump_type"],
        "engine": r["engine"],
        "database_name": r["database_name"],
        "host": r["host"],
        "file_path": r["file_path"] or "",
        "file_size_kb": r["file_size_kb"],
        "tables_included": r["tables_included"],
        "rows_included": r["rows_included"],
        "status": r["status"],
        "created_at": ca.isoformat() if hasattr(ca, "isoformat") else str(ca),
    }


def _verify_target_confirmation(target_cfg: dict, dry_run: bool, confirmation: Optional[str]) -> None:
    """Enforce target database name confirmation before live dump execution."""
    if dry_run:
        return
    target_db_name = (target_cfg.get("database") or target_cfg.get("schema") or "").strip()
    if not confirmation or confirmation.strip().upper() != target_db_name.upper():
        raise HTTPException(
            status_code=400,
            detail=f"Safety verification failed: Confirmation '{confirmation or ''}' does not match target database '{target_db_name}'",
        )


# ---------------------------------------------------------------------------
# POST /api/dumps/import – Import uploaded .sql file or raw SQL content
# ---------------------------------------------------------------------------
@router.post("/import", response_model=DumpImportResponse)
async def import_dump_upload(
    target_config: str = Form(...),
    file: Optional[UploadFile] = File(None),
    sql_content: Optional[str] = Form(None),
    dry_run: bool = Form(True),
    stop_on_error: bool = Form(True),
    target_db_confirmation: Optional[str] = Form(""),
    current_user: dict = Depends(get_optional_current_user),
):
    """
    Import a SQL dump (uploaded .sql file or raw SQL text) into a target database.
    """
    try:
        parsed_cfg = DatabaseConfig.model_validate_json(target_config)
    except ValidationError as ve:
        raise HTTPException(status_code=400, detail=f"Invalid target_config: {ve}")

    target_cfg = parsed_cfg.model_dump(by_alias=True)
    _verify_target_confirmation(target_cfg, dry_run, target_db_confirmation)

    raw_sql = ""
    if file is not None:
        raw_bytes = await file.read()
        if not raw_bytes:
            raise HTTPException(status_code=400, detail="Uploaded dump file is empty.")
        try:
            raw_sql = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            raise HTTPException(status_code=400, detail="Uploaded file must be UTF-8 encoded SQL text.")
    elif sql_content and sql_content.strip():
        raw_sql = sql_content
    else:
        raise HTTPException(status_code=400, detail="Provide either a .sql file or SQL content to import.")

    try:
        return import_sql_dump(
            sql_content=raw_sql,
            db_config=target_cfg,
            dry_run=dry_run,
            stop_on_error=stop_on_error,
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        logger.error(f"[Dump Import] failed: {e}")
        raise HTTPException(status_code=500, detail=f"Dump import failed: {e}")


# ---------------------------------------------------------------------------
# POST /api/dumps/{id}/import – Import an existing generated dump record
# ---------------------------------------------------------------------------
@router.post("/{id}/import", response_model=DumpImportResponse)
def import_existing_dump(
    id: int,
    req: DumpImportByIdRequest,
    current_user: dict = Depends(get_optional_current_user),
):
    """
    Import a previously generated dump artifact (by ID) into a target database.
    """
    user_id = current_user["id"] if current_user else 1
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM db_dumps WHERE id=%s AND user_id=%s", (id, user_id))
        row = cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Dump not found")

    file_path = row["file_path"]
    if not file_path or not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Dump file not found on disk")

    target_cfg = req.target_config.model_dump(by_alias=True)
    _verify_target_confirmation(target_cfg, req.dry_run, req.target_db_confirmation)

    with open(file_path, "r", encoding="utf-8", errors="replace") as f:
        raw_sql = f.read()

    try:
        return import_sql_dump(
            sql_content=raw_sql,
            db_config=target_cfg,
            dry_run=req.dry_run,
            stop_on_error=req.stop_on_error,
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        logger.error(f"[Dump Import id={id}] failed: {e}")
        raise HTTPException(status_code=500, detail=f"Dump import failed: {e}")

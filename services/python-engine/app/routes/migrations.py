import json
import logging
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, Depends
from app.models import MigrationGenerateRequest, MigrationExecuteRequest
from app.adapters.factory import get_adapter
from app.engine.migration_generator import generate_migration_plan
from app.auth import get_optional_current_user, require_project_permission
from app.database import get_db
from app.routes.chat import record_project_event
from app.routes.notifications import notify_project_members

logger = logging.getLogger("dblens.migrations")
router = APIRouter(tags=["Migration Execution"])


@router.post("/api/migrations/generate")
@router.post("/api/migration/generate")
def generate_migration(req: MigrationGenerateRequest):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT report_data FROM comparison_reports WHERE id = %s", (req.report_id,))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Comparison report not found")
        data = json.loads(row["report_data"])

    target_cfg = data.get("target", {})
    schema_diffs = data.get("schema_diffs", [])
    data_diffs = data.get("data_diffs", [])

    statements = generate_migration_plan(schema_diffs, data_diffs, target_cfg)

    # Filter according to safety mode
    if req.safety_mode == "safe":
        filtered = [s for s in statements if s.get("level") == "safe"]
    elif req.safety_mode == "standard":
        filtered = [s for s in statements if s.get("level") in ("safe", "standard")]
    else:
        filtered = statements

    return {
        "report_id": req.report_id,
        "safety_mode": req.safety_mode,
        "total_statements": len(statements),
        "active_statements": len(filtered),
        "statements": filtered
    }


@router.post("/api/migrations/execute")
@router.post("/api/migration/execute")
def execute_migration(req: MigrationExecuteRequest, current_user: dict = Depends(get_optional_current_user)):
    target_cfg = None
    project_id = None
    project_name = None

    if req.report_id:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT cr.report_data, cr.project_id, p.name as project_name
                FROM comparison_reports cr
                LEFT JOIN projects p ON p.id = cr.project_id
                WHERE cr.id = %s
            """, (req.report_id,))
            row = cursor.fetchone()
            if row:
                data = json.loads(row["report_data"])
                target_cfg = data.get("target")
                project_id = row["project_id"]
                project_name = row["project_name"] or (f"Project #{project_id}" if project_id else "Ad-hoc Comparison")

    if not target_cfg and req.target_config:
        target_cfg = req.target_config.model_dump(by_alias=True)

    if not target_cfg:
        raise HTTPException(status_code=400, detail="Missing target database configuration")

    if project_id:
        require_project_permission(
            current_user,
            project_id,
            "migration_dry_run" if req.dry_run else "migration_execute",
        )

    # Safety Guard: Confirmation must match target database or schema name
    target_db_name = target_cfg.get("database") or target_cfg.get("schema") or ""
    if not req.dry_run and req.target_db_confirmation and req.target_db_confirmation.strip().upper() != target_db_name.strip().upper():
        raise HTTPException(
            status_code=400,
            detail=f"Safety verification failed: Confirmation '{req.target_db_confirmation}' does not match target database '{target_db_name}'"
        )

    adapter = get_adapter(target_cfg, is_source=False)

    results: List[Dict[str, Any]] = []
    executed_count = 0
    failed_count = 0

    stmts = req.get_statements()
    for stmt_sql in stmts:
        clean_sql = stmt_sql.strip()
        if not clean_sql or clean_sql.startswith("--"):
            continue
        res = adapter.execute_statement(clean_sql, dry_run=req.dry_run)
        res["statement"] = clean_sql
        res["latency_ms"] = res.get("duration_ms", 0.0)
        if res.get("success"):
            if req.dry_run:
                res.setdefault("message", "[DRY RUN] Simulated validation passed (Target database untouched)")
            else:
                res.setdefault("message", f"Executed successfully in {res['latency_ms']} ms (Rows affected: {res.get('rows_affected', 0)})")
        else:
            res.setdefault("message", f"Execution failed: {res.get('error', 'Unknown error')}")
        results.append(res)
        if res.get("success"):
            executed_count += 1
        else:
            failed_count += 1

    # Record into migration_history table
    history_id = None
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO migration_history 
                (report_id, project_id, project_name, target_engine, target_database, 
                 total_statements, executed_count, failed_count, dry_run, statements_json, execution_log)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
            """, (
                req.report_id,
                project_id,
                project_name or "Target Migration",
                target_cfg.get("engine", "").upper(),
                target_db_name,
                len(results),
                executed_count,
                failed_count,
                bool(req.dry_run),
                json.dumps(stmts),
                json.dumps(results)
            ))
            history_id = cursor.fetchone()["id"]
            conn.commit()
    except Exception as e:
        logger.warning(f"Failed to record migration history: {e}")

    if project_id:
        actor = current_user.get("username", "User") if current_user else "System"
        mode = "Dry-Run" if req.dry_run else "Live Migration"
        record_project_event(
            project_id,
            current_user["id"] if current_user else None,
            f"{actor} ran {mode} on {target_db_name}: {executed_count} succeeded, {failed_count} failed.",
        )
        notify_project_members(
            project_id=project_id,
            title=f"{mode} {'Failed' if failed_count > 0 else 'Completed'}",
            message=f"{actor} ran {mode} on {target_db_name}: {executed_count} succeeded, {failed_count} failed.",
            status="failed" if failed_count > 0 else "completed",
            route=f"/execution/{req.report_id or 1}",
        )

    return {
        "history_id": history_id,
        "dry_run": req.dry_run,
        "target_engine": target_cfg.get("engine", "").upper(),
        "target_database": target_db_name,
        "total_attempted": len(results),
        "executed_count": executed_count,
        "failed_count": failed_count,
        "execution_log": results
    }


@router.get("/api/migrations/history")
def get_migration_history(report_id: Optional[int] = None, project_id: Optional[int] = None):
    with get_db() as conn:
        cursor = conn.cursor()
        query = "SELECT * FROM migration_history WHERE 1=1"
        params = []
        if report_id:
            query += " AND report_id = %s"
            params.append(report_id)
        if project_id:
            query += " AND project_id = %s"
            params.append(project_id)
        query += " ORDER BY created_at DESC, id DESC"
        cursor.execute(query, params)
        rows = cursor.fetchall()

        result = []
        for r in rows:
            ca = r["created_at"]
            result.append({
                "id": r["id"],
                "report_id": r["report_id"],
                "project_id": r["project_id"],
                "project_name": r["project_name"] or "Ad-hoc Run",
                "target_engine": r["target_engine"],
                "target_database": r["target_database"],
                "total_statements": r["total_statements"],
                "executed_count": r["executed_count"],
                "failed_count": r["failed_count"],
                "dry_run": bool(r["dry_run"]),
                "statements": json.loads(r["statements_json"]) if r["statements_json"] else [],
                "created_at": ca.isoformat() if hasattr(ca, "isoformat") else str(ca)
            })
        return result


@router.get("/api/migrations/history/{history_id}")
def get_migration_history_detail(history_id: int):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM migration_history WHERE id = %s", (history_id,))
        r = cursor.fetchone()
        if not r:
            raise HTTPException(status_code=404, detail=f"Migration run #{history_id} not found")
        ca = r["created_at"]
        return {
            "id": r["id"],
            "report_id": r["report_id"],
            "project_id": r["project_id"],
            "project_name": r["project_name"] or "Ad-hoc Run",
            "target_engine": r["target_engine"],
            "target_database": r["target_database"],
            "total_statements": r["total_statements"],
            "executed_count": r["executed_count"],
            "failed_count": r["failed_count"],
            "dry_run": bool(r["dry_run"]),
            "statements": json.loads(r["statements_json"]) if r["statements_json"] else [],
            "execution_log": json.loads(r["execution_log"]) if r["execution_log"] else [],
            "created_at": ca.isoformat() if hasattr(ca, "isoformat") else str(ca)
        }


@router.delete("/api/migrations/history/{history_id}")
def delete_migration_history(history_id: int):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM migration_history WHERE id = %s", (history_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail=f"Migration run #{history_id} not found")
        conn.commit()
    return {"success": True, "message": f"Migration run #{history_id} removed"}


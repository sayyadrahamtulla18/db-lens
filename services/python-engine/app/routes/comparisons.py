import json
import time
import uuid
from typing import List, Dict, Any
from fastapi import APIRouter, HTTPException, Depends
from app.models import ComparisonRunRequest, DatabaseConfig, TableListRequest
from app.adapters.factory import get_adapter
from app.engine.comparator import DatabaseComparator
from app.auth import get_optional_current_user, require_project_permission
from app.database import get_db
from app.routes.chat import record_project_event
from app.routes.notifications import notify_project_members

router = APIRouter(prefix="/api/comparisons", tags=["Comparisons & Engine"])


@router.post("/tables")
def get_tables(req: TableListRequest):
    adapter = get_adapter(req.config.model_dump(by_alias=True))
    tables = adapter.get_tables()
    return {"tables": tables, "count": len(tables)}


@router.post("/run")
def run_comparison(req: ComparisonRunRequest, current_user: dict = Depends(get_optional_current_user)):
    user_id = current_user["id"] if current_user else 1

    src_cfg = None
    tgt_cfg = None
    project_name = req.name or "Ad-hoc Comparison"
    project_id = req.project_id

    # If project_id is given, load configs from DB and enforce project permission
    diff_start_ts = time.perf_counter()
    diff_task_key = f"diff:{project_id}:{uuid.uuid4().hex[:8]}" if project_id else None
    if project_id:
        require_project_permission(current_user, project_id, "run_scan")
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name, source_config, target_config FROM projects WHERE id = %s", (project_id,))
            row = cursor.fetchone()
            if row:
                project_name = row["name"]
                src_cfg = json.loads(row["source_config"])
                tgt_cfg = json.loads(row["target_config"])
        actor_start = current_user.get("username", "User") if current_user else "System"
        notify_project_members(
            project_id=project_id,
            title=f"Comparison Started: {project_name}",
            message=f"{actor_start} started a {req.scan_type} comparison scan.",
            status="started",
            route=f"/dashboard",
            task_key=diff_task_key,
            progress=15,
        )

    if not src_cfg and req.source_config:
        src_cfg = req.source_config.model_dump(by_alias=True)
    if not tgt_cfg and req.target_config:
        tgt_cfg = req.target_config.model_dump(by_alias=True)

    if not src_cfg or not tgt_cfg:
        raise HTTPException(status_code=400, detail="Missing source or target database configuration")

    # Instantiate adapters
    src_adapter = get_adapter(src_cfg, is_source=True)
    tgt_adapter = get_adapter(tgt_cfg, is_source=False)

    # Normalize scan_type aliases from UI labels → internal engine tokens
    _scan_alias = {
        "schema only": "schema", "schema-only": "schema", "schema_only": "schema",
        "structure": "schema", "deep structure": "schema", "deep_structure": "schema",
        "full deep scan": "full", "full_deep_scan": "full",
        "schema": "schema", "full": "full", "master_data": "master_data",
    }
    normalized_scan = _scan_alias.get((req.scan_type or "schema").lower().strip(), "schema")

    comparator = DatabaseComparator(src_adapter, tgt_adapter)
    result = comparator.compare(
        scan_type=normalized_scan,
        selected_tables=req.selected_tables
    )

    # Save to comparison_reports history table
    metrics_json = json.dumps(result["metrics"])
    report_payload = {
        "project_name": project_name,
        "scan_type": req.scan_type,
        "status": result["status"],
        "source": src_cfg,
        "target": tgt_cfg,
        "metrics": result["metrics"],
        "schema_diffs": result["schema_diffs"],
        "data_diffs": result["data_diffs"],
        "migration_statements": result["migration_statements"]
    }
    report_json = json.dumps(report_payload)

    with get_db() as conn:
        cursor = conn.cursor()
        if not project_id:
            cursor.execute("SELECT id FROM projects WHERE user_id = %s AND name = %s", (user_id, project_name))
            existing_proj = cursor.fetchone()
            if existing_proj:
                project_id = existing_proj["id"]
            else:
                src_json = json.dumps(src_cfg)
                tgt_json = json.dumps(tgt_cfg)
                cursor.execute("""
                    INSERT INTO projects (user_id, name, source_config, target_config)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id
                """, (user_id, project_name, src_json, tgt_json))
                project_id = cursor.fetchone()["id"]

        cursor.execute("""
            INSERT INTO comparison_reports (project_id, user_id, scan_type, status, summary_metrics, report_data)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id
        """, (project_id, user_id, req.scan_type, result["status"], metrics_json, report_json))
        report_id = cursor.fetchone()["id"]

    actor = current_user.get("username", "User") if current_user else "System"
    record_project_event(
        project_id,
        user_id,
        f"{actor} ran {req.scan_type} comparison (Report #{report_id}, status: {result['status']}).",
    )
    duration_ms = round((time.perf_counter() - diff_start_ts) * 1000, 2)
    notify_project_members(
        project_id=project_id,
        title=f"Comparison Completed: {project_name}",
        message=f"{actor} completed {req.scan_type} comparison (Report #{report_id}, status: {result['status']}).",
        status="completed",
        route=f"/comparison/{report_id}",
        task_key=diff_task_key,
        progress=100,
        duration_ms=duration_ms,
    )

    report_payload["run_id"] = report_id
    report_payload["id"] = report_id
    return report_payload


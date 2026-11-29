"""
Async Job Queue & Live Progress Tracking Routes.
Offloads long-running comparisons, dumps, and migrations to background workers
and exposes polling endpoints for the Angular frontend.
"""
from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, status

from app.auth import get_optional_current_user
from app.jobs.queue import job_dispatcher
from app.jobs.store import job_store
from app.models import ComparisonRunRequest, DumpRequest, MigrationExecuteRequest
from app.routes.comparisons import run_comparison
from app.routes.dumps import create_dump_record, _run_dump_task
from app.routes.migrations import execute_migration

router = APIRouter(prefix="/api/jobs", tags=["Async Jobs & Progress"])


@router.post("/comparisons", status_code=status.HTTP_202_ACCEPTED)
def enqueue_comparison_job(
    req: ComparisonRunRequest,
    current_user: dict = Depends(get_optional_current_user),
):
    user_id = current_user["id"] if current_user else 1
    label = req.name or f"Comparison ({req.scan_type or 'schema'})"

    def task(progress_cb):
        progress_cb(30, "Running schema & data comparison engine")
        result = run_comparison(req, current_user)
        progress_cb(90, "Finalizing comparison report")
        return result

    return job_dispatcher.enqueue("comparison", user_id, label, task)


@router.post("/dumps", status_code=status.HTTP_202_ACCEPTED)
def enqueue_dump_job(
    req: DumpRequest,
    current_user: dict = Depends(get_optional_current_user),
):
    user_id = current_user["id"] if current_user else 1
    label = f"SQL Dump: {req.dump_name} ({req.dump_version})"

    def task(progress_cb):
        progress_cb(25, "Creating dump metadata record")
        db_cfg = req.db_config.model_dump(by_alias=True)
        row = create_dump_record(user_id, req, db_cfg, status="running")
        dump_id = row["id"]

        progress_cb(55, "Streaming DDL/DML SQL statements to artifact file")
        _run_dump_task(
            dump_id=dump_id,
            db_config=db_cfg,
            dump_type=req.dump_type,
            dump_name=req.dump_name,
            dump_version=req.dump_version,
            selected_tables=req.selected_tables,
            include_drop=req.include_drop_statements,
            include_comments=req.include_comments,
        )
        progress_cb(90, "Verifying dump artifact")
        return {"dump_id": dump_id, "dump_name": req.dump_name}

    return job_dispatcher.enqueue("dump", user_id, label, task)


@router.post("/migrations", status_code=status.HTTP_202_ACCEPTED)
def enqueue_migration_job(
    req: MigrationExecuteRequest,
    current_user: dict = Depends(get_optional_current_user),
):
    user_id = current_user["id"] if current_user else 1
    label = f"Migration Execution ({len(req.statements or [])} statements)"

    def task(progress_cb):
        progress_cb(35, "Executing DDL/DML migration statements")
        result = execute_migration(req, current_user)
        progress_cb(90, "Recording migration audit log")
        return result

    return job_dispatcher.enqueue("migration", user_id, label, task)


@router.get("/{job_id}")
def get_job_status(job_id: str) -> Dict[str, Any]:
    job = job_store.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.get("")
def list_recent_jobs(limit: int = 25) -> List[Dict[str, Any]]:
    return job_store.list_jobs(limit=max(1, min(100, limit)))

import json
from typing import List, Dict, Any
from fastapi import APIRouter, HTTPException, Depends, status
from app.models import (
    ProjectCreateRequest,
    ProjectResponse,
)
from app.auth import get_optional_current_user
from app.database import get_db, ensure_user_starter_data

router = APIRouter(prefix="/api/projects", tags=["Projects & Workspaces"])


def _row_to_project(r) -> dict:
    # Normalize the primary source/target from db_pairs[0] if no legacy config
    src = json.loads(r["source_config"]) if r["source_config"] else {}
    tgt = json.loads(r["target_config"]) if r["target_config"] else {}
    db_pairs = json.loads(r["db_pairs"]) if r["db_pairs"] else None
    tags = json.loads(r["tags"]) if r["tags"] else None
    created_at = r["created_at"]
    last_run = r["last_run"] if "last_run" in r.keys() else None
    return {
        "id": r["id"],
        "user_id": r["user_id"],
        "name": r["name"],
        "description": r["description"],
        "client": r["client"],
        "tags": tags,
        "source_config": src,
        "target_config": tgt,
        "db_pairs": db_pairs,
        "created_at": created_at.isoformat() if hasattr(created_at, "isoformat") else str(created_at),
        "latest_report_id": r["latest_report_id"] if "latest_report_id" in r.keys() else None,
        "status": (r["last_status"] or "PENDING").upper() if "last_status" in r.keys() else "PENDING",
        "last_run": last_run.isoformat() if hasattr(last_run, "isoformat") else last_run,
        "scan_count": r["scan_count"] if "scan_count" in r.keys() else 0,
    }


@router.get("", response_model=List[ProjectResponse])
def list_projects(current_user: dict = Depends(get_optional_current_user)):
    user_id = current_user["id"] if current_user else 1
    ensure_user_starter_data(user_id)
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT p.id, p.user_id, p.name, p.description, p.client, p.tags,
                   p.source_config, p.target_config, p.db_pairs, p.created_at,
                   lr.id AS latest_report_id, lr.status AS last_status, lr.created_at AS last_run,
                   COALESCE(sc.scan_count, 0) AS scan_count
            FROM projects p
            LEFT JOIN (
                SELECT id, project_id, status, created_at,
                       ROW_NUMBER() OVER (PARTITION BY project_id ORDER BY id DESC) as rn
                FROM comparison_reports
            ) lr ON lr.project_id = p.id AND lr.rn = 1
            LEFT JOIN (
                SELECT project_id, COUNT(*) AS scan_count
                FROM comparison_reports
                GROUP BY project_id
            ) sc ON sc.project_id = p.id
            WHERE p.user_id = %s
            ORDER BY p.id DESC
        """, (user_id,))
        rows = cursor.fetchall()
        return [_row_to_project(r) for r in rows]


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(req: ProjectCreateRequest, current_user: dict = Depends(get_optional_current_user)):
    user_id = current_user["id"] if current_user else 1

    # Resolve primary source/target: use db_pairs[0] if no legacy single pair provided
    if req.db_pairs and len(req.db_pairs) > 0:
        primary_src = req.db_pairs[0].source_config
        primary_tgt = req.db_pairs[0].target_config
    elif req.source_config and req.target_config:
        primary_src = req.source_config
        primary_tgt = req.target_config
    else:
        raise HTTPException(status_code=400, detail="Provide either source_config+target_config or at least one db_pair")

    src_json = json.dumps(primary_src.model_dump(by_alias=True))
    tgt_json = json.dumps(primary_tgt.model_dump(by_alias=True))
    db_pairs_json = json.dumps([
        {
            "pair_name": p.pair_name,
            "source_config": p.source_config.model_dump(by_alias=True),
            "target_config": p.target_config.model_dump(by_alias=True)
        } for p in req.db_pairs
    ]) if req.db_pairs else None
    tags_json = json.dumps(req.tags) if req.tags else None

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO projects (user_id, name, description, client, tags, source_config, target_config, db_pairs)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id, user_id, name, description, client, tags, source_config, target_config, db_pairs, created_at
        """, (user_id, req.name, req.description, req.client, tags_json, src_json, tgt_json, db_pairs_json))
        row = cursor.fetchone()
        return _row_to_project(row)


@router.get("/{id}", response_model=ProjectResponse)
def get_project(id: int, current_user: dict = Depends(get_optional_current_user)):
    user_id = current_user["id"] if current_user else 1
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT p.id, p.user_id, p.name, p.description, p.client, p.tags,
                   p.source_config, p.target_config, p.db_pairs, p.created_at,
                   lr.id AS latest_report_id, lr.status AS last_status, lr.created_at AS last_run
            FROM projects p
            LEFT JOIN (
                SELECT id, project_id, status, created_at,
                       ROW_NUMBER() OVER (PARTITION BY project_id ORDER BY id DESC) as rn
                FROM comparison_reports
            ) lr ON lr.project_id = p.id AND lr.rn = 1
            WHERE p.id = %s AND p.user_id = %s
        """, (id, user_id))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Project not found")
        return _row_to_project(row)


@router.patch("/{id}", response_model=ProjectResponse)
def update_project(id: int, req: ProjectCreateRequest, current_user: dict = Depends(get_optional_current_user)):
    """Update project metadata: name, description, client, tags, and db_pairs."""
    user_id = current_user["id"] if current_user else 1

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM projects WHERE id = %s AND user_id = %s", (id, user_id))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Project not found")

        # Resolve primary source/target
        if req.db_pairs and len(req.db_pairs) > 0:
            primary_src = req.db_pairs[0].source_config
            primary_tgt = req.db_pairs[0].target_config
        elif req.source_config and req.target_config:
            primary_src = req.source_config
            primary_tgt = req.target_config
        else:
            raise HTTPException(status_code=400, detail="Provide either source_config+target_config or at least one db_pair")

        src_json = json.dumps(primary_src.model_dump(by_alias=True))
        tgt_json = json.dumps(primary_tgt.model_dump(by_alias=True))
        db_pairs_json = json.dumps([
            {
                "pair_name": p.pair_name,
                "source_config": p.source_config.model_dump(by_alias=True),
                "target_config": p.target_config.model_dump(by_alias=True)
            } for p in req.db_pairs
        ]) if req.db_pairs else None
        tags_json = json.dumps(req.tags) if req.tags else None

        cursor.execute("""
            UPDATE projects
            SET name=%s, description=%s, client=%s, tags=%s, source_config=%s, target_config=%s, db_pairs=%s
            WHERE id=%s AND user_id=%s
            RETURNING id, user_id, name, description, client, tags, source_config, target_config, db_pairs, created_at
        """, (req.name, req.description, req.client, tags_json, src_json, tgt_json, db_pairs_json, id, user_id))
        row = cursor.fetchone()
        return _row_to_project(row)


@router.get("/{id}/reports")
def get_project_reports(id: int, current_user: dict = Depends(get_optional_current_user)):
    user_id = current_user["id"] if current_user else 1
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT r.id, r.project_id, r.scan_type, r.status, r.summary_metrics, r.created_at
            FROM comparison_reports r
            WHERE r.project_id = %s
            ORDER BY r.id DESC
        """, (id,))
        rows = cursor.fetchall()
        reports = []
        for r in rows:
            metrics = json.loads(r["summary_metrics"]) if r["summary_metrics"] else {}
            ca = r["created_at"]
            reports.append({
                "id": r["id"],
                "project_id": r["project_id"],
                "scan_type": r["scan_type"],
                "status": r["status"],
                "metrics": metrics,
                "created_at": ca.isoformat() if hasattr(ca, "isoformat") else str(ca)
            })
        return reports


@router.delete("/{id}")
def delete_project(id: int, current_user: dict = Depends(get_optional_current_user)):
    user_id = current_user["id"] if current_user else 1
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM projects WHERE id = %s AND user_id = %s", (id, user_id))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Project not found")
        return {"success": True, "message": "Project deleted"}


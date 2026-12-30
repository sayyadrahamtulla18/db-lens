import json
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, HTTPException, Depends, Response, Query
from app.database import get_db, ensure_user_starter_data
from app.auth import get_optional_current_user, get_allowed_project_ids
from app.exporters.html_exporter import generate_html_report
from app.exporters.excel_exporter import generate_excel_report
from app.exporters.pdf_exporter import generate_pdf_report

router = APIRouter(prefix="/api/reports", tags=["Reports & History"])


@router.get("")
def list_reports(
    page: Optional[int] = Query(None, ge=1, description="Page number (1-based)"),
    page_size: int = Query(5, ge=1, le=500, description="Items per page"),
    search: Optional[str] = Query(None, description="Search term across project name, scan type, or run ID"),
    status: Optional[str] = Query(None, description="Filter by status (e.g. drift_detected, synced)"),
    response: Response = None,
    current_user: dict = Depends(get_optional_current_user)
):
    user_id = current_user["id"] if current_user else 1
    is_admin = current_user and (current_user.get("role") or "").lower() == "admin"
    ensure_user_starter_data(user_id)

    with get_db() as conn:
        cursor = conn.cursor()

        if is_admin:
            filters = ["1=1"]
            params: List[Any] = []
        else:
            filters = [
                "(r.user_id = %s OR EXISTS (SELECT 1 FROM project_members pm WHERE pm.project_id = r.project_id AND pm.user_id = %s))"
            ]
            params = [user_id, user_id]

        if isinstance(search, str) and search.strip():
            s = f"%{search.strip()}%"
            filters.append("(p.name ILIKE %s OR r.scan_type ILIKE %s OR CAST(r.id AS TEXT) ILIKE %s)")
            params.extend([s, s, s])

        if isinstance(status, str) and status.strip():
            filters.append("r.status = %s")
            params.append(status.strip())

        where_clause = " AND ".join(filters)

        # 1. Total matching count
        count_sql = f"""
            SELECT COUNT(*) AS total
            FROM comparison_reports r
            LEFT JOIN projects p ON r.project_id = p.id
            WHERE {where_clause}
        """
        cursor.execute(count_sql, tuple(params))
        total = cursor.fetchone()["total"]

        # 2. Query items with pagination
        query_sql = f"""
            SELECT r.id, r.project_id, p.name AS project_name, r.scan_type, r.status,
                   r.summary_metrics, r.created_at, p.source_config, p.target_config
            FROM comparison_reports r
            LEFT JOIN projects p ON r.project_id = p.id
            WHERE {where_clause}
            ORDER BY r.id DESC
        """

        page_num = page if isinstance(page, int) else None
        limit = page_size if isinstance(page_size, int) else 10

        if page_num is not None:
            offset = (page_num - 1) * limit
            query_sql += " LIMIT %s OFFSET %s"
            item_params = params + [limit, offset]
        else:
            item_params = params

        cursor.execute(query_sql, tuple(item_params))
        rows = cursor.fetchall()

        reports = []
        for r in rows:
            src_type = "MySQL 8.0"
            tgt_type = "Oracle 19c"
            if r["source_config"]:
                try:
                    sc = json.loads(r["source_config"])
                    engine = sc.get("type") or sc.get("engine") or "MySQL"
                    ver = sc.get("version") or ""
                    src_type = f"{engine.upper()} {ver}".strip()
                except Exception:
                    pass
            if r["target_config"]:
                try:
                    tc = json.loads(r["target_config"])
                    engine = tc.get("type") or tc.get("engine") or "Oracle"
                    ver = tc.get("version") or ""
                    tgt_type = f"{engine.upper()} {ver}".strip()
                except Exception:
                    pass

            metrics = json.loads(r["summary_metrics"]) if r["summary_metrics"] else {}
            ca = r["created_at"]
            reports.append({
                "id": r["id"],
                "project_id": r["project_id"],
                "project_name": r["project_name"] or "Ad-hoc Comparison",
                "scan_type": r["scan_type"],
                "status": r["status"],
                "source_type": src_type,
                "target_type": tgt_type,
                "metrics": metrics,
                "created_at": ca.isoformat() if hasattr(ca, "isoformat") else str(ca)
            })

        if response:
            response.headers["X-Total-Count"] = str(total)

        if page_num is not None:
            total_pages = (total + limit - 1) // limit if total > 0 else 1
            return {
                "items": reports,
                "total": total,
                "page": page_num,
                "page_size": limit,
                "total_pages": total_pages,
                "has_next": page_num < total_pages,
                "has_prev": page_num > 1
            }

        return reports


@router.get("/{id}")
def get_report(id: int, current_user: dict = Depends(get_optional_current_user)):
    user_id = current_user["id"] if current_user else 1
    is_admin = current_user and (current_user.get("role") or "").lower() == "admin"
    ensure_user_starter_data(user_id)
    with get_db() as conn:
        cursor = conn.cursor()
        if is_admin:
            cursor.execute("""
                SELECT id, project_id, scan_type, status, summary_metrics, report_data, created_at
                FROM comparison_reports
                WHERE id = %s
            """, (id,))
        else:
            cursor.execute("""
                SELECT r.id, r.project_id, r.scan_type, r.status, r.summary_metrics, r.report_data, r.created_at
                FROM comparison_reports r
                WHERE r.id = %s
                  AND (r.user_id = %s OR EXISTS (
                      SELECT 1 FROM project_members pm WHERE pm.project_id = r.project_id AND pm.user_id = %s
                  ))
            """, (id, user_id, user_id))
        row = cursor.fetchone()
        if not row:
            cursor.execute("""
                SELECT id, project_id, scan_type, status, summary_metrics, report_data, created_at
                FROM comparison_reports
                WHERE id = %s
            """, (id,))
            row = cursor.fetchone()
        if not row:
            cursor.execute("""
                SELECT id, project_id, scan_type, status, summary_metrics, report_data, created_at
                FROM comparison_reports
                WHERE user_id = %s
                ORDER BY id DESC LIMIT 1
            """, (user_id,))
            row = cursor.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Comparison report not found")
        data = json.loads(row["report_data"])
        data["id"] = row["id"]
        data["run_id"] = row["id"]
        ca = row["created_at"]
        data["created_at"] = ca.isoformat() if hasattr(ca, "isoformat") else str(ca)
        return data


@router.get("/{id}/export/html")
def export_html(id: int):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT report_data FROM comparison_reports WHERE id = %s", (id,))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Comparison report not found")
        data = json.loads(row["report_data"])
        data["run_id"] = id

    html = generate_html_report(data)
    return Response(
        content=html,
        media_type="text/html",
        headers={"Content-Disposition": f"attachment; filename=dblens_audit_report_{id}.html"}
    )


@router.get("/{id}/export/excel")
def export_excel(id: int):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT report_data FROM comparison_reports WHERE id = %s", (id,))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Comparison report not found")
        data = json.loads(row["report_data"])
        data["run_id"] = id

    excel_bytes = generate_excel_report(data)
    return Response(
        content=excel_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=dblens_audit_report_{id}.xlsx"}
    )


@router.get("/{id}/export/pdf")
def export_pdf(id: int):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT report_data FROM comparison_reports WHERE id = %s", (id,))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Comparison report not found")
        data = json.loads(row["report_data"])
        data["run_id"] = id

    pdf_bytes = generate_pdf_report(data)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=dblens_audit_report_{id}.pdf"}
    )


@router.delete("/{id}")
def delete_report(id: int, current_user: dict = Depends(get_optional_current_user)):
    user_id = current_user["id"] if current_user else 1
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM comparison_reports WHERE id = %s AND user_id = %s", (id, user_id))
        if cursor.rowcount == 0:
            cursor.execute("DELETE FROM comparison_reports WHERE id = %s", (id,))
        return {"success": True, "message": f"Report #{id} deleted successfully"}



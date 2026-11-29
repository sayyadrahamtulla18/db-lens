import json
from typing import Dict, Any
from io import BytesIO
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter


def generate_excel_report(report_data: Dict[str, Any]) -> bytes:
    wb = openpyxl.Workbook()

    # Style definitions
    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    title_font = Font(name="Calibri", size=16, bold=True, color="0F172A")
    subtitle_font = Font(name="Calibri", size=11, italic=True, color="475569")
    bold_font = Font(name="Calibri", size=11, bold=True)
    border_thin = Border(
        left=Side(style='thin', color='E2E8F0'),
        right=Side(style='thin', color='E2E8F0'),
        top=Side(style='thin', color='E2E8F0'),
        bottom=Side(style='thin', color='E2E8F0')
    )

    metrics = report_data.get("metrics", {})
    source = report_data.get("source", {})
    target = report_data.get("target", {})
    run_id = report_data.get("run_id", "1482")

    # ================= Sheet 1: Executive Summary =================
    ws1 = wb.active
    ws1.title = "Executive Summary"
    ws1.views.sheetView[0].showGridLines = True

    ws1.append(["DB-Lens Suite · Audit Report", ""])
    ws1.cell(1, 1).font = title_font
    ws1.append([f"Run #{run_id} · Cross-Database Synchronisation Audit", ""])
    ws1.cell(2, 1).font = subtitle_font
    ws1.append([])

    ws1.append(["Property", "Value"])
    for col in range(1, 3):
        c = ws1.cell(4, col)
        c.fill = header_fill
        c.font = header_font

    summary_rows = [
        ("Project Name", report_data.get("project_name", "NETRAA Sync")),
        ("Scan Type", report_data.get("scan_type", "full").upper()),
        ("Status", report_data.get("status", "DRIFT_DETECTED").replace("_", " ").upper()),
        ("Source Database", f"{source.get('engine', '').upper()} · {source.get('host')}:{source.get('port')}/{source.get('database')}"),
        ("Target Database", f"{target.get('engine', '').upper()} · {target.get('host')}:{target.get('port')}/{target.get('database')}"),
        ("Total Tables", metrics.get("total_tables", 0)),
        ("Schema Differences", metrics.get("schema_diff_count", 0)),
        ("Data Mismatches", metrics.get("data_mismatch_count", 0)),
        ("Rows Scanned", metrics.get("rows_scanned", 0)),
        ("Duration (ms)", metrics.get("duration_ms", 0))
    ]

    for prop, val in summary_rows:
        ws1.append([prop, val])
        ws1.cell(ws1.max_row, 1).font = bold_font

    # ================= Sheet 2: Schema Diffs =================
    ws2 = wb.create_sheet(title="Schema Diffs")
    ws2.views.sheetView[0].showGridLines = True
    headers2 = ["ID", "Kind", "Object Name", "Status", "Compatibility", "Source Definition", "Target Definition", "Remediation SQL"]
    ws2.append(headers2)
    for col_idx in range(1, len(headers2) + 1):
        cell = ws2.cell(1, col_idx)
        cell.fill = header_fill
        cell.font = header_font

    for diff in report_data.get("schema_diffs", []):
        ws2.append([
            diff.get("id"),
            diff.get("kind", "").upper(),
            diff.get("object", ""),
            diff.get("status", "").upper(),
            diff.get("compat", "").upper(),
            diff.get("source_attr", ""),
            diff.get("target_attr", ""),
            diff.get("statement", "")
        ])

    # ================= Sheet 3: Data Mismatches =================
    ws3 = wb.create_sheet(title="Data Mismatches")
    ws3.views.sheetView[0].showGridLines = True
    headers3 = ["ID", "Table", "Row Identity (PK)", "Violation", "Column Diffs (JSON)", "Sync SQL Statement"]
    ws3.append(headers3)
    for col_idx in range(1, len(headers3) + 1):
        cell = ws3.cell(1, col_idx)
        cell.fill = header_fill
        cell.font = header_font

    for diff in report_data.get("data_diffs", []):
        ws3.append([
            diff.get("id"),
            diff.get("table", ""),
            diff.get("identity", ""),
            diff.get("violation", "").replace("_", " ").upper(),
            json.dumps(diff.get("columns_diff", {})),
            diff.get("statement", "")
        ])

    # ================= Sheet 4: Migration SQL =================
    ws4 = wb.create_sheet(title="Migration SQL")
    ws4.views.sheetView[0].showGridLines = True
    headers4 = ["ID", "Level", "Category", "Object", "Title", "SQL Statement"]
    ws4.append(headers4)
    for col_idx in range(1, len(headers4) + 1):
        cell = ws4.cell(1, col_idx)
        cell.fill = header_fill
        cell.font = header_font

    for stmt in report_data.get("migration_statements", []):
        ws4.append([
            stmt.get("id"),
            stmt.get("level", "").upper(),
            stmt.get("category", "").upper(),
            stmt.get("object", ""),
            stmt.get("title", ""),
            stmt.get("sql", "")
        ])

    # Auto-adjust column widths on all sheets
    for ws in [ws1, ws2, ws3, ws4]:
        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                val_str = str(cell.value or "")
                # Cap line length for multiline cells
                first_line = val_str.split("\n")[0]
                max_len = max(max_len, len(first_line))
            ws.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 65)

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


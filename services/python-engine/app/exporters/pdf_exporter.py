from typing import Dict, Any
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    HRFlowable
)


def generate_pdf_report(report_data: Dict[str, Any]) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=20,
        leading=24,
        textColor=colors.HexColor('#0F172A')
    )
    subtitle_style = ParagraphStyle(
        'DocSub',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        leading=14,
        textColor=colors.HexColor('#64748B')
    )
    h2_style = ParagraphStyle(
        'SectionHeading',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=13,
        leading=16,
        textColor=colors.HexColor('#1E293B'),
        spaceAfter=6
    )
    body_style = ParagraphStyle(
        'Body',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=12,
        textColor=colors.HexColor('#334155')
    )
    code_style = ParagraphStyle(
        'Code',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=8,
        leading=10,
        textColor=colors.HexColor('#0F172A')
    )

    elements = []

    # Title & Header
    run_id = report_data.get("run_id", "1482")
    project_name = report_data.get("project_name", "NETRAA Core Sync")
    status = report_data.get("status", "DRIFT_DETECTED").replace("_", " ").upper()
    elements.append(Paragraph(f"DB-Lens Audit Report · #{run_id}", title_style))
    elements.append(Paragraph(f"Project: <strong>{project_name}</strong> · Status: <strong>{status}</strong>", subtitle_style))
    elements.append(Spacer(1, 10))
    elements.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#0284C7'), spaceAfter=14))

    # Connection Strip Table
    source = report_data.get("source", {})
    target = report_data.get("target", {})
    conn_data = [
        [
            Paragraph(f"<b>SOURCE:</b> {source.get('engine', '').upper()}<br/><font color='#64748B'>{source.get('host')}:{source.get('port')}/{source.get('database')}</font>", body_style),
            Paragraph("➔", ParagraphStyle('Arrow', fontName='Helvetica-Bold', fontSize=14, alignment=1, textColor=colors.HexColor('#0284C7'))),
            Paragraph(f"<b>TARGET:</b> {target.get('engine', '').upper()}<br/><font color='#64748B'>{target.get('host')}:{target.get('port')}/{target.get('database')}</font>", body_style)
        ]
    ]
    conn_table = Table(conn_data, colWidths=[240, 40, 240])
    conn_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F8FAFC')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#CBD5E1')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('LEFTPADDING', (0, 0), (-1, -1), 12),
        ('RIGHTPADDING', (0, 0), (-1, -1), 12),
    ]))
    elements.append(conn_table)
    elements.append(Spacer(1, 14))

    # Metrics Summary Grid
    metrics = report_data.get("metrics", {})
    metrics_data = [
        ["Total Tables", "Schema Diffs", "Data Mismatches", "Scan Duration"],
        [
            str(metrics.get("total_tables", 0)),
            str(metrics.get("schema_diff_count", 0)),
            str(metrics.get("data_mismatch_count", 0)),
            f"{metrics.get('duration_ms', 0)} ms"
        ]
    ]
    metrics_table = Table(metrics_data, colWidths=[130, 130, 130, 130])
    metrics_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1E293B')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('BACKGROUND', (0, 1), (-1, 1), colors.HexColor('#F1F5F9')),
        ('FONTNAME', (0, 1), (-1, 1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 1), (-1, 1), 14),
        ('TEXTCOLOR', (1, 1), (1, 1), colors.HexColor('#DC2626')),  # Red for schema diffs
        ('TEXTCOLOR', (2, 1), (2, 1), colors.HexColor('#D97706')),  # Amber for data diffs
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#CBD5E1')),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(metrics_table)
    elements.append(Spacer(1, 18))

    # Section 1: Schema Diffs
    elements.append(Paragraph("1. Detected Schema Differences", h2_style))
    schema_diffs = report_data.get("schema_diffs", [])
    if schema_diffs:
        schema_rows = [["Kind", "Object", "Status", "Compatibility", "Source Attr", "Target Attr"]]
        for diff in schema_diffs[:15]:  # Top 15 in PDF summary
            schema_rows.append([
                diff.get("kind", "").upper(),
                Paragraph(f"<b>{diff.get('object', '')}</b>", body_style),
                diff.get("status", "").upper(),
                diff.get("compat", "").upper(),
                Paragraph(diff.get("source_attr", "")[:60], body_style),
                Paragraph(diff.get("target_attr", "")[:60], body_style),
            ])
        s_table = Table(schema_rows, colWidths=[55, 120, 65, 75, 105, 105])
        s_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0F172A')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 8),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        elements.append(s_table)
    else:
        elements.append(Paragraph("No structural differences detected.", body_style))

    elements.append(Spacer(1, 18))

    # Section 2: Data Mismatches
    elements.append(Paragraph("2. Data Consistency Overview", h2_style))
    data_diffs = report_data.get("data_diffs", [])
    if data_diffs:
        data_rows = [["Table", "Identity (PK)", "Violation", "Sync Action"]]
        for d in data_diffs[:8]:
            data_rows.append([
                d.get("table", ""),
                Paragraph(d.get("identity", ""), body_style),
                d.get("violation", "").replace("_", " ").upper(),
                Paragraph(f"<font color='#0284C7'>{d.get('statement', '')[:80]}...</font>", code_style)
            ])
        d_table = Table(data_rows, colWidths=[100, 110, 90, 220])
        d_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0F172A')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 8),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        elements.append(d_table)
    else:
        elements.append(Paragraph("No data mismatches found.", body_style))

    elements.append(Spacer(1, 24))

    # Compliance & Sign-off Block
    signoff_data = [
        [
            Paragraph("<strong>Audited & Approved By:</strong>", body_style),
            Paragraph("<strong>Database Administrator Sign-off:</strong>", body_style)
        ],
        [
            Paragraph("Name: ______________________<br/>Date: ______________________", body_style),
            Paragraph("Signature: ______________________<br/>Date: ______________________", body_style)
        ]
    ]
    signoff_table = Table(signoff_data, colWidths=[260, 260])
    signoff_table.setStyle(TableStyle([
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#CBD5E1')),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F8FAFC')),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('LEFTPADDING', (0, 0), (-1, -1), 12),
        ('RIGHTPADDING', (0, 0), (-1, -1), 12),
    ]))
    elements.append(signoff_table)

    doc.build(elements)
    return buffer.getvalue()


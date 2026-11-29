import json
from typing import Dict, Any


def generate_html_report(report_data: Dict[str, Any]) -> str:
    metrics = report_data.get("metrics", {})
    schema_diffs = report_data.get("schema_diffs", [])
    data_diffs = report_data.get("data_diffs", [])
    migration = report_data.get("migration_statements", [])
    source = report_data.get("source", {})
    target = report_data.get("target", {})
    run_id = report_data.get("run_id", "Run")
    project_name = report_data.get("project_name", "DB-Lens Comparison")

    schema_rows_html = "".join([
        f"""
        <tr>
          <td><span class="badge badge-{diff.get('kind', 'table')}">{diff.get('kind', '').upper()}</span></td>
          <td><strong>{diff.get('object', '')}</strong><br><small style="color:#64748b">{diff.get('subtitle', '')}</small></td>
          <td><span class="status status-{diff.get('status', '')}">{diff.get('status', '').upper()}</span></td>
          <td><span class="compat compat-{diff.get('compat', 'compatible')}">{diff.get('compat', '').upper()}</span></td>
          <td><code>{diff.get('source_attr', '')}</code></td>
          <td><code>{diff.get('target_attr', '')}</code></td>
        </tr>
        """ for diff in schema_diffs
    ]) or "<tr><td colspan='6' style='text-align:center;padding:24px;color:#64748b'>No schema differences detected. Both databases are structurally identical.</td></tr>"

    data_rows_html = "".join([
        f"""
        <tr>
          <td><strong>{diff.get('table', '')}</strong></td>
          <td><code>{diff.get('identity', '')}</code></td>
          <td><span class="status status-{diff.get('violation', '')}">{diff.get('violation', '').replace('_', ' ').upper()}</span></td>
          <td><pre style="margin:0;font-size:11px">{json.dumps(diff.get('columns_diff', {}), indent=1)}</pre></td>
          <td><pre style="margin:0;font-size:11px;background:#f8fafc;padding:6px;border-radius:4px">{diff.get('statement', '')}</pre></td>
        </tr>
        """ for diff in data_diffs
    ]) or "<tr><td colspan='5' style='text-align:center;padding:24px;color:#64748b'>No data mismatches found. Row content is synchronized.</td></tr>"

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>DB-Lens Audit Report #{run_id}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; background: #0f172a; color: #f8fafc; margin: 0; padding: 32px 20px; }}
    .container {{ max-width: 1200px; margin: 0 auto; background: #1e293b; border-radius: 12px; border: 1px solid #334155; padding: 32px; box-shadow: 0 10px 25px rgba(0,0,0,0.5); }}
    .header {{ display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 1px solid #334155; padding-bottom: 24px; margin-bottom: 28px; }}
    .logo {{ font-size: 24px; font-weight: 700; color: #38bdf8; display: flex; align-items: center; gap: 8px; }}
    .badge {{ display: inline-block; padding: 3px 8px; border-radius: 4px; font-size: 11px; font-weight: 600; text-transform: uppercase; }}
    .badge-table {{ background: #0284c7; color: #fff; }}
    .badge-column {{ background: #8b5cf6; color: #fff; }}
    .badge-index {{ background: #059669; color: #fff; }}
    .badge-fk {{ background: #d97706; color: #fff; }}
    .status {{ font-weight: 600; font-size: 11px; padding: 2px 6px; border-radius: 4px; }}
    .status-missing {{ background: #fef2f2; color: #dc2626; }}
    .status-extra {{ background: #eff6ff; color: #2563eb; }}
    .status-modified {{ background: #fffbeb; color: #d97706; }}
    .compat-compatible {{ color: #10b981; }}
    .compat-conversion {{ color: #f59e0b; }}
    .compat-incompatible {{ color: #ef4444; }}
    .metrics-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; margin-bottom: 32px; }}
    .metric-card {{ background: #0f172a; border: 1px solid #334155; border-radius: 8px; padding: 16px; }}
    .metric-val {{ font-size: 28px; font-weight: 700; color: #38bdf8; margin-top: 4px; }}
    .metric-sub {{ font-size: 12px; color: #94a3b8; }}
    .conn-strip {{ display: flex; align-items: center; gap: 16px; background: #0f172a; padding: 14px 20px; border-radius: 8px; margin-bottom: 28px; border: 1px solid #334155; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 12px; font-size: 13px; }}
    th {{ text-align: left; background: #0f172a; padding: 12px; border-bottom: 2px solid #334155; color: #94a3b8; font-size: 12px; text-transform: uppercase; }}
    td {{ padding: 12px; border-bottom: 1px solid #334155; vertical-align: top; }}
    h2 {{ font-size: 18px; margin-top: 32px; margin-bottom: 12px; border-bottom: 1px solid #334155; padding-bottom: 8px; }}
    code {{ background: #0f172a; padding: 2px 6px; border-radius: 4px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11.5px; color: #cbd5e1; }}
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <div>
        <div class="logo">⚡ DB-Lens Suite</div>
        <h1 style="margin: 8px 0 4px 0; font-size: 22px;">Audit Report #{run_id}</h1>
        <div style="color: #94a3b8; font-size: 14px;">{project_name} · Scan type: <strong>{report_data.get('scan_type', 'schema').upper()}</strong></div>
      </div>
      <div style="text-align: right;">
        <span class="badge" style="background:#ef4444;color:#fff;padding:6px 12px;font-size:13px">{report_data.get('status', 'SUCCESS').replace('_', ' ').upper()}</span>
        <div style="color:#94a3b8;font-size:12px;margin-top:6px;">Generated automatically by DB-Lens Engine</div>
      </div>
    </div>

    <div class="conn-strip">
      <div><strong>Source:</strong> {source.get('engine', 'MySQL').upper()} · {source.get('host', 'localhost')}:{source.get('port', '3306')}/{source.get('database', '')}</div>
      <div style="color:#38bdf8;font-size:18px;">➔</div>
      <div><strong>Target:</strong> {target.get('engine', 'Oracle').upper()} · {target.get('host', 'localhost')}:{target.get('port', '1521')}/{target.get('database', '')}</div>
    </div>

    <div class="metrics-grid">
      <div class="metric-card">
        <div class="metric-sub">Total Tables Inspected</div>
        <div class="metric-val">{metrics.get('total_tables', 0)}</div>
      </div>
      <div class="metric-card">
        <div class="metric-sub">Structural Differences</div>
        <div class="metric-val" style="color:#ef4444">{metrics.get('schema_diff_count', 0)}</div>
      </div>
      <div class="metric-card">
        <div class="metric-sub">Data Mismatches</div>
        <div class="metric-val" style="color:#f59e0b">{metrics.get('data_mismatch_count', 0)}</div>
      </div>
      <div class="metric-card">
        <div class="metric-sub">Duration</div>
        <div class="metric-val" style="color:#10b981">{metrics.get('duration_ms', 0)} ms</div>
      </div>
    </div>

    <h2>1. Schema Differences ({len(schema_diffs)})</h2>
    <table>
      <thead>
        <tr>
          <th>Kind</th>
          <th>Object</th>
          <th>Status</th>
          <th>Compatibility</th>
          <th>Source Definition</th>
          <th>Target Definition</th>
        </tr>
      </thead>
      <tbody>
        {schema_rows_html}
      </tbody>
    </table>

    <h2>2. Data Differences ({len(data_diffs)})</h2>
    <table>
      <thead>
        <tr>
          <th>Table</th>
          <th>Row Identity</th>
          <th>Violation</th>
          <th>Column Differences</th>
          <th>Sync SQL</th>
        </tr>
      </thead>
      <tbody>
        {data_rows_html}
      </tbody>
    </table>
  </div>
</body>
</html>
"""
    return html_content


import html
import logging
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs

from config import get_odoo_credentials
from ledger import SyncLedger
from models import IncomingInquiry
from odoo_client import OdooClient
from sync_engine import OdooSyncEngine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("web_ui")

# Initialize Odoo connection and SQLite ledger once when the server starts
creds = get_odoo_credentials()
odoo = OdooClient(
    url=creds["host"],
    db=creds["database"],
    username=creds["user"],
    password=creds["password"],
)
odoo.authenticate()
ledger = SyncLedger("sync_ledger.db")
engine = OdooSyncEngine(odoo, ledger)


def render_page(banner: str = "") -> bytes:
    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>Odoo Lead Sync Portal</title>
  <style>
    body {{ font-family: system-ui, sans-serif; max-width: 560px; margin: 40px auto; padding: 0 16px; background: #f8fafc; color: #0f172a; }}
    .card {{ background: #ffffff; padding: 24px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.06); }}
    h1 {{ font-size: 1.35rem; margin-top: 0; }}
    label {{ display: block; font-weight: 600; margin-top: 12px; font-size: 0.9rem; }}
    input, textarea {{ width: 100%; padding: 9px 10px; margin-top: 4px; border: 1px solid #cbd5e1; border-radius: 6px; box-sizing: border-box; font-size: 0.95rem; }}
    button {{ margin-top: 18px; width: 100%; padding: 11px; background: #714B67; color: white; border: none; border-radius: 6px; font-size: 1rem; font-weight: 600; cursor: pointer; }}
    button:hover {{ background: #5a3a52; }}
    .banner {{ padding: 12px; border-radius: 6px; margin-bottom: 16px; background: #ecfdf5; border: 1px solid #10b981; color: #065f46; font-weight: 500; }}
    .banner.error {{ background: #fef2f2; border-color: #ef4444; color: #991b1b; }}
    .meta {{ font-size: 0.8rem; color: #64748b; margin-bottom: 14px; }}
  </style>
</head>
<body>
  <div class="card">
    <h1>Odoo 20 Lead Intake &amp; Sync</h1>
    <div class="meta">Connected to: <strong>{html.escape(creds['host'])}</strong> ({html.escape(creds['database'])})</div>
    {banner}
    <form method="POST" action="/">
      <label>External Inquiry ID *</label>
      <input name="external_id" placeholder="e.g. WEB-301" required />

      <label>Customer Name *</label>
      <input name="customer_name" placeholder="e.g. Hamza Tariq" required />

      <label>Email *</label>
      <input type="email" name="email" placeholder="e.g. hamza@company.pk" required />

      <label>Phone *</label>
      <input name="phone" placeholder="e.g. +92-300-1234567" required />

      <label>Company Name *</label>
      <input name="company_name" placeholder="e.g. Apex Systems" required />

      <label>Project Title *</label>
      <input name="project_title" placeholder="e.g. Odoo ERP Implementation" required />

      <label>Expected Revenue (USD) *</label>
      <input type="number" step="0.01" name="expected_revenue" placeholder="e.g. 5000.00" required />

      <label>Notes</label>
      <textarea name="notes" rows="3" placeholder="Optional project requirements..."></textarea>

      <button type="submit">Sync Inquiry to Odoo</button>
    </form>
  </div>
</body>
</html>"""
    return page.encode("utf-8")


class SyncRequestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(render_page())

    def do_POST(self):
        content_length = int(self.headers.get("Content-Length", 0))
        raw_body = self.rfile.read(content_length).decode("utf-8")
        form = parse_qs(raw_body)

        def field(name: str) -> str:
            return form.get(name, [""])[0]

        try:
            inquiry = IncomingInquiry(
                external_id=field("external_id"),
                customer_name=field("customer_name"),
                email=field("email"),
                phone=field("phone"),
                company_name=field("company_name"),
                project_title=field("project_title"),
                expected_revenue=float(field("expected_revenue")),
                notes=field("notes"),
            )
            status = engine.sync_inquiry(inquiry)

            if status == "synced":
                banner = f'<div class="banner">Synced [{html.escape(inquiry.external_id)}] to Odoo CRM!</div>'
            elif status == "skipped":
                banner = f'<div class="banner error">Skipped: [{html.escape(inquiry.external_id)}] was already synced in SQLite ledger.</div>'
            else:
                banner = f'<div class="banner error">Failed to sync [{html.escape(inquiry.external_id)}]. Check terminal logs.</div>'
        except ValueError as exc:
            banner = f'<div class="banner error">Invalid input: {html.escape(str(exc))}</div>'

        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(render_page(banner))


if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 8000), SyncRequestHandler)
    logger.info("Web UI running at http://127.0.0.1:8000 (Press Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down Web UI...")
    finally:
        ledger.close()
        server.server_close()
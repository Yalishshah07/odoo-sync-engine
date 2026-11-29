import logging
from odoo_client import OdooClient
from models import IncomingInquiry
from ledger import SyncLedger
from loaders import load_inquiries_from_csv
from config import get_odoo_credentials

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("sync_engine.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger("sync_engine")


class OdooSyncEngine:
    """Handles deduplication, local state tracking, and syncing inquiries into Odoo."""

    def __init__(self, client: OdooClient, ledger: SyncLedger):
        self.client = client
        self.ledger = ledger

    def get_or_create_partner(self, inquiry: IncomingInquiry) -> int:
        """Searches Odoo by email. Returns existing partner ID or creates a new one."""
        existing = self.client.call_kw(
            model="res.partner",
            method="search_read",
            args=[[["email", "=", inquiry.email]]],
            kwargs={"fields": ["id", "name"], "limit": 1},
        )

        if existing:
            partner_id = existing[0]["id"]
            logger.info("Found existing customer in Odoo: %s (ID: %d)", existing[0]["name"], partner_id)
            return partner_id

        new_id = self.client.call_kw(
            model="res.partner",
            method="create",
            args=[inquiry.to_partner_vals()],
        )
        logger.info("Created NEW customer in Odoo: %s (ID: %d)", inquiry.customer_name, new_id)
        return new_id

    def sync_inquiry(self, inquiry: IncomingInquiry) -> str:
        """Syncs one inquiry. Returns status: 'synced', 'skipped', or 'failed'."""
        inquiry.clean()
        logger.info("Checking inquiry [%s] from %s...", inquiry.external_id, inquiry.customer_name)

        if self.ledger.is_already_synced(inquiry.external_id):
            logger.info("SKIPPED: [%s] was already synced previously.", inquiry.external_id)
            return "skipped"

        try:
            partner_id = self.get_or_create_partner(inquiry)
            lead_id = self.client.call_kw(
                model="crm.lead",
                method="create",
                args=[inquiry.to_lead_vals(partner_id)],
            )
            logger.info("Created CRM Opportunity in Odoo (Lead ID: %d)", lead_id)
            self.ledger.record_sync(inquiry.external_id, partner_id, lead_id)
            return "synced"
        except Exception as exc:
            logger.error("FAILED [%s]: %s", inquiry.external_id, exc)
            return "failed"

    def run_batch(self, inquiries: list[IncomingInquiry], parse_errors: list[str]) -> dict:
        """Processes a full batch and returns execution counts."""
        stats = {"synced": 0, "skipped": 0, "failed": len(parse_errors)}

        for err in parse_errors:
            logger.warning("CSV Parse Error -> %s", err)

        for item in inquiries:
            status = self.sync_inquiry(item)
            stats[status] += 1

        return stats


if __name__ == "__main__":
    creds = get_odoo_credentials()
    odoo = OdooClient(
        url=creds["host"],
        db=creds["database"],
        username=creds["user"],
        password=creds["password"],
    )
    odoo.authenticate()

    ledger = SyncLedger("sync_ledger.db")

    try:
        inquiries, parse_errors = load_inquiries_from_csv("leads.csv")
        engine = OdooSyncEngine(odoo, ledger)
        summary = engine.run_batch(inquiries, parse_errors)

        logger.info(
            "=== Sync Run Summary | Synced: %d | Skipped: %d | Failed: %d ===",
            summary["synced"],
            summary["skipped"],
            summary["failed"],
        )
    finally:
        ledger.close()
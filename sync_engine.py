from odoo_client import OdooClient, create_demo_session
from models import IncomingInquiry
from ledger import SyncLedger
from loaders import load_inquiries_from_csv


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
            print(f"  -> Found existing customer in Odoo: {existing[0]['name']} (ID: {partner_id})")
            return partner_id

        new_id = self.client.call_kw(
            model="res.partner",
            method="create",
            args=[inquiry.to_partner_vals()],
        )
        print(f"  -> Created NEW customer in Odoo: {inquiry.customer_name} (ID: {new_id})")
        return new_id

    def sync_inquiry(self, inquiry: IncomingInquiry) -> str:
        """Syncs one inquiry. Returns status: 'synced', 'skipped', or 'failed'."""
        inquiry.clean()
        print(f"\nChecking inquiry [{inquiry.external_id}] from {inquiry.customer_name}...")

        if self.ledger.is_already_synced(inquiry.external_id):
            print(f"  -> SKIPPED: [{inquiry.external_id}] was already synced previously.")
            return "skipped"

        try:
            partner_id = self.get_or_create_partner(inquiry)
            lead_id = self.client.call_kw(
                model="crm.lead",
                method="create",
                args=[inquiry.to_lead_vals(partner_id)],
            )
            print(f"  -> Created CRM Opportunity in Odoo (Lead ID: {lead_id})")
            self.ledger.record_sync(inquiry.external_id, partner_id, lead_id)
            return "synced"
        except Exception as exc:
            print(f"  -> FAILED [{inquiry.external_id}]: {exc}")
            return "failed"

    def run_batch(self, inquiries: list[IncomingInquiry], parse_errors: list[str]) -> dict:
        """Processes a full batch and returns execution counts."""
        stats = {"synced": 0, "skipped": 0, "failed": len(parse_errors)}

        for err in parse_errors:
            print(f"\n[CSV Parse Error] {err}")

        for item in inquiries:
            status = self.sync_inquiry(item)
            stats[status] += 1

        return stats


if __name__ == "__main__":
    session = create_demo_session()
    odoo = OdooClient(
        url=session["host"],
        db=session["database"],
        username=session["user"],
        password=session["password"],
    )
    odoo.authenticate()

    ledger = SyncLedger("sync_ledger.db")

    try:
        inquiries, parse_errors = load_inquiries_from_csv("leads.csv")
        engine = OdooSyncEngine(odoo, ledger)
        summary = engine.run_batch(inquiries, parse_errors)

        print("\n=== Sync Run Summary ===")
        print(f"Synced:  {summary['synced']}")
        print(f"Skipped: {summary['skipped']}")
        print(f"Failed:  {summary['failed']}")
    finally:
        ledger.close()
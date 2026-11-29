from odoo_client import OdooClient, create_demo_session
from models import IncomingInquiry


class OdooSyncEngine:
    """Handles duplicate checks and syncs incoming inquiries into Odoo."""

    def __init__(self, client: OdooClient):
        self.client = client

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

        # Not found -> call 'create' on res.partner. Odoo returns the new integer ID!
        new_id = self.client.call_kw(
            model="res.partner",
            method="create",
            args=[inquiry.to_partner_vals()],
        )
        print(f"  -> Created NEW customer in Odoo: {inquiry.customer_name} (ID: {new_id})")
        return new_id

    def sync_inquiry(self, inquiry: IncomingInquiry) -> int:
        """Cleans an inquiry, links/creates the customer, and creates a CRM Opportunity."""
        inquiry.clean()
        print(f"\nProcessing inquiry [{inquiry.external_id}] from {inquiry.customer_name}...")

        partner_id = self.get_or_create_partner(inquiry)

        lead_id = self.client.call_kw(
            model="crm.lead",
            method="create",
            args=[inquiry.to_lead_vals(partner_id)],
        )
        print(f"  -> Created CRM Opportunity in Odoo (Lead ID: {lead_id})")
        return lead_id


if __name__ == "__main__":
    # 1. Spin up free Odoo 20 demo sandbox and authenticate
    session = create_demo_session()
    odoo = OdooClient(
        url=session["host"],
        db=session["database"],
        username=session["user"],
        password=session["password"],
    )
    odoo.authenticate()

    # 2. Simulate 3 incoming website inquiries (Notice #1 and #3 have the SAME email!)
    sample_inquiries = [
        IncomingInquiry(
            external_id="WEB-101",
            customer_name="  Sara Ahmed ",
            email="SARA@TECHFLOW.IO",
            phone="+92-300-1234567",
            company_name="TechFlow Solutions",
            project_title="Odoo Inventory & POS Setup",
            expected_revenue=4500.0,
            notes="Needs multi-warehouse barcode scanning.",
        ),
        IncomingInquiry(
            external_id="WEB-102",
            customer_name="Bilal Khan",
            email="bilal@greenlogistics.pk",
            phone="+92-321-9876543",
            company_name="Green Logistics",
            project_title="Fleet & Accounting Integration",
            expected_revenue=7200.0,
            notes="Migrating from Excel spreadsheets.",
        ),
        IncomingInquiry(
            external_id="WEB-103",
            customer_name="Sara Ahmed",
            email="sara@techflow.io",
            phone="+92-300-1234567",
            company_name="TechFlow Solutions",
            project_title="Phase 2: E-Commerce Connector",
            expected_revenue=3000.0,
            notes="Follow-up project from same client.",
        ),
    ]

    # 3. Run the sync engine
    engine = OdooSyncEngine(odoo)
    for item in sample_inquiries:
        engine.sync_inquiry(item)
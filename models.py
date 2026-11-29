from dataclasses import dataclass


@dataclass
class IncomingInquiry:
    """Represents a raw customer inquiry coming from an external website or API."""
    external_id: str
    customer_name: str
    email: str
    phone: str
    company_name: str
    project_title: str
    expected_revenue: float
    notes: str = ""

    def clean(self) -> None:
        """Normalizes whitespace and casing before sending data to Odoo."""
        self.customer_name = self.customer_name.strip()
        self.email = self.email.strip().lower()
        self.phone = self.phone.strip()
        self.company_name = self.company_name.strip()
        self.project_title = self.project_title.strip()

    def to_partner_vals(self) -> dict:
        """Maps our clean data to Odoo's 'res.partner' (Contact) column names."""
        return {
            "name": self.customer_name,
            "email": self.email,
            "phone": self.phone,
            "company_type": "person",
        }

    def to_lead_vals(self, partner_id: int) -> dict:
        """Maps our clean data to Odoo's 'crm.lead' column names, linked to partner_id."""
        return {
            "name": f"{self.project_title} ({self.company_name})",
            "partner_id": partner_id,  # Links this opportunity to the Contact in Odoo!
            "email_from": self.email,
            "phone": self.phone,
            "expected_revenue": self.expected_revenue,
            "description": f"[External ID: {self.external_id}]\n{self.notes}",
        }
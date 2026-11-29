import xmlrpc.client
import httpx


class OdooClient:
    """Modern Odoo 19/20 API Client using session-authenticated JSON calls."""

    def __init__(self, url: str, db: str, username: str, password: str):
        self.url = url.rstrip("/")
        self.db = db
        self.username = username
        self.password = password
        # httpx.Client automatically stores and sends session cookies across requests
        self.client = httpx.Client(base_url=self.url, timeout=30.0)
        self.uid = None

    def authenticate(self) -> int:
        """Logs in via Odoo's web session endpoint and stores the session cookie."""
        payload = {
            "jsonrpc": "2.0",
            "method": "call",
            "params": {
                "db": self.db,
                "login": self.username,
                "password": self.password,
            },
        }
        response = self.client.post("/web/session/authenticate", json=payload)
        response.raise_for_status()
        data = response.json()

        if "error" in data:
            raise RuntimeError(f"Login failed: {data['error']['data']['message']}")

        self.uid = data["result"]["uid"]
        return self.uid

    def call_kw(self, model: str, method: str, args: list, kwargs: dict | None = None):
        """Executes any ORM method (search_read, create, write) on an Odoo model."""
        payload = {
            "jsonrpc": "2.0",
            "method": "call",
            "params": {
                "model": model,
                "method": method,
                "args": args,
                "kwargs": kwargs or {},
            },
        }
        response = self.client.post(f"/web/dataset/call_kw/{model}/{method}", json=payload)
        response.raise_for_status()
        data = response.json()

        if "error" in data:
            raise RuntimeError(f"Odoo Error on {model}.{method}: {data['error']['data']['message']}")

        return data["result"]


def create_demo_session() -> dict:
    """Provisions a free temporary Odoo 20 database from demo.odoo.com."""
    print("Requesting a free Odoo demo database...")
    start_proxy = xmlrpc.client.ServerProxy("https://demo.odoo.com/start")
    demo_info = start_proxy.start()
    print(f"Connected! Server URL: {demo_info['host']}")
    print(f"Database Name: {demo_info['database']}")
    return demo_info


if __name__ == "__main__":
    session = create_demo_session()

    # Initialize our client and log in
    odoo = OdooClient(
        url=session["host"],
        db=session["database"],
        username=session["user"],
        password=session["password"],
    )
    uid = odoo.authenticate()
    print(f"Authenticated successfully! Your Odoo User ID (uid) is: {uid}")

    # Fetch the first 5 companies from res.partner
    companies = odoo.call_kw(
        model="res.partner",
        method="search_read",
        args=[[["is_company", "=", True]]],
        kwargs={"fields": ["id", "name", "email", "country_id"], "limit": 5},
    )

    print("\n--- First 5 Companies in Odoo ---")
    for company in companies:
        print(f"ID: {company['id']} | Name: {company['name']} | Email: {company.get('email')}")

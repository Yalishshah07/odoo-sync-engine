import time
import logging
import xmlrpc.client
import httpx

logger = logging.getLogger(__name__)


def create_demo_session(max_retries: int = 3) -> dict:
    """Requests a temporary free Odoo 20 SaaS demo instance via XML-RPC with retries."""
    logger.info("Requesting a free Odoo demo database...")
    for attempt in range(1, max_retries + 1):
        try:
            common = xmlrpc.client.ServerProxy("https://demo.odoo.com/start")
            data = common.start()
            logger.info("Connected! Server URL: %s | DB: %s", data["host"], data["database"])
            return data
        except Exception as exc:
            if attempt == max_retries:
                logger.error("Failed to provision Odoo demo session after %d attempts.", attempt)
                raise
            wait_seconds = 2 ** (attempt - 1)  # 1s, then 2s
            logger.warning(
                "Demo server error (attempt %d/%d): %s. Retrying in %ds...",
                attempt,
                max_retries,
                exc,
                wait_seconds,
            )
            time.sleep(wait_seconds)


class OdooClient:
    """Session-authenticated JSON-RPC client for Odoo 20 with automatic HTTP retries."""

    def __init__(self, url: str, db: str, username: str, password: str, max_retries: int = 3):
        self.url = url.rstrip("/")
        self.db = db
        self.username = username
        self.password = password
        self.max_retries = max_retries
        self.uid: int | None = None
        # httpx.Client automatically stores and sends session cookies across requests
        self.session = httpx.Client(base_url=self.url, timeout=30.0)

    def authenticate(self) -> int:
        """Logs into Odoo and stores the session cookie for subsequent call_kw requests."""
        payload = {
            "jsonrpc": "2.0",
            "method": "call",
            "params": {
                "db": self.db,
                "login": self.username,
                "password": self.password,
            },
        }
        resp = self.session.post("/web/session/authenticate", json=payload)
        resp.raise_for_status()
        data = resp.json()

        if "error" in data:
            raise RuntimeError(f"Authentication failed: {data['error']['data']['message']}")

        self.uid = data["result"]["uid"]
        logger.info("Authenticated successfully! Odoo User ID (uid): %s", self.uid)
        return self.uid

    def call_kw(self, model: str, method: str, args: list, kwargs: dict | None = None):
        """Executes an Odoo ORM method via JSON-RPC with exponential backoff on transient failures."""
        endpoint = f"/web/dataset/call_kw/{model}/{method}"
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

        for attempt in range(1, self.max_retries + 1):
            try:
                resp = self.session.post(endpoint, json=payload)
                resp.raise_for_status()
                data = resp.json()

                if "error" in data:
                    raise RuntimeError(
                        f"Odoo Error on {model}.{method}: {data['error']['data']['message']}"
                    )
                return data["result"]

            except (httpx.RequestError, httpx.HTTPStatusError) as exc:
                if attempt == self.max_retries:
                    logger.error(
                        "Network failure on %s.%s after %d attempts.", model, method, attempt
                    )
                    raise
                wait_seconds = 2 ** (attempt - 1)  # 1s, then 2s
                logger.warning(
                    "Transient network error on %s.%s (attempt %d/%d): %s. Retrying in %ds...",
                    model,
                    method,
                    attempt,
                    self.max_retries,
                    exc,
                    wait_seconds,
                )
                time.sleep(wait_seconds)
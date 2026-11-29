import os
from pathlib import Path
from odoo_client import create_demo_session


def load_dotenv(env_path: str = ".env") -> None:
    """Loads KEY=VALUE pairs from a local .env file into os.environ if present."""
    path = Path(env_path)
    if not path.exists():
        return

    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def get_odoo_credentials() -> dict:
    """Returns real Odoo credentials from environment variables, or spins up a demo session."""
    load_dotenv()

    url = os.getenv("ODOO_URL")
    db = os.getenv("ODOO_DB")
    user = os.getenv("ODOO_USER")
    password = os.getenv("ODOO_PASSWORD")

    if all([url, db, user, password]):
        return {"host": url, "database": db, "user": user, "password": password}

    return create_demo_session()
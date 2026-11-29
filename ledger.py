import sqlite3
from datetime import datetime, timezone


class SyncLedger:
    """Local SQLite database that tracks which external inquiries have already been synced."""

    def __init__(self, db_path: str = "sync_ledger.db"):
        # Connect to (or automatically create) the local SQLite file
        self.conn = sqlite3.connect(db_path)
        self._create_table()

    def _create_table(self) -> None:
        """Creates the tracking table if this is the first time running the script."""
        query = """
        CREATE TABLE IF NOT EXISTS synced_inquiries (
            external_id TEXT PRIMARY KEY,
            partner_id INTEGER NOT NULL,
            lead_id INTEGER NOT NULL,
            synced_at TEXT NOT NULL
        )
        """
        self.conn.execute(query)
        self.conn.commit()

    def is_already_synced(self, external_id: str) -> bool:
        """Returns True if external_id exists in our local logbook, False otherwise."""
        cursor = self.conn.execute(
            "SELECT 1 FROM synced_inquiries WHERE external_id = ?",
            (external_id,),
        )
        row = cursor.fetchone()
        return row is not None

    def record_sync(self, external_id: str, partner_id: int, lead_id: int) -> None:
        """Saves a completed sync into our local logbook."""
        timestamp = datetime.now(timezone.utc).isoformat()
        self.conn.execute(
            """
            INSERT INTO synced_inquiries (external_id, partner_id, lead_id, synced_at)
            VALUES (?, ?, ?, ?)
            """,
            (external_id, partner_id, lead_id, timestamp),
        )
        self.conn.commit()

    def close(self) -> None:
        """Cleanly closes the database file connection."""
        self.conn.close()
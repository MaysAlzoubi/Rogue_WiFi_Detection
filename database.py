import sqlite3
from pathlib import Path
from datetime import datetime


# ==========================================================
# DATABASE LOCATION
# ==========================================================

BASE_DIR = Path(__file__).resolve().parent
DATABASE_FILE = BASE_DIR / "rogue_wifi.db"


# ==========================================================
# DATABASE CLASS
# ==========================================================

class Database:
    def __init__(self, database_path=DATABASE_FILE):
        self.database_path = str(database_path)
        self.create_tables()
        self._migrate_trusted_networks()
        self._create_indexes()
        self._remove_duplicate_detected_aps()

    # ======================================================
    # CONNECTION
    # ======================================================

    def connect(self):
        connection = sqlite3.connect(self.database_path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 15000")
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @staticmethod
    def _now():
        return datetime.now().isoformat(timespec="seconds")

    @staticmethod
    def _normalize_bssid(bssid):
        return (bssid or "").strip().upper()

    # ======================================================
    # CREATE TABLES
    # ======================================================

    def create_tables(self):
        with self.connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS trusted_networks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ssid TEXT NOT NULL,
                    bssid TEXT NOT NULL UNIQUE,
                    description TEXT,
                    network_type TEXT NOT NULL DEFAULT 'Other',
                    approval_reason TEXT DEFAULT '',
                    updated_at TEXT DEFAULT '',
                    added_at TEXT NOT NULL
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS detected_aps (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ssid TEXT NOT NULL,
                    bssid TEXT NOT NULL,
                    signal INTEGER,
                    channel INTEGER,
                    authentication TEXT,
                    encryption TEXT,
                    status TEXT NOT NULL,
                    detected_at TEXT NOT NULL
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ssid TEXT NOT NULL,
                    bssid TEXT NOT NULL,
                    signal INTEGER,
                    alert_type TEXT NOT NULL,
                    message TEXT,
                    created_at TEXT NOT NULL,
                    status TEXT NOT NULL
                )
            """)


    def _migrate_trusted_networks(self):
        """Add trust-management metadata to existing trusted_networks tables."""
        with self.connect() as connection:
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(trusted_networks)").fetchall()}
            if "network_type" not in columns:
                connection.execute("ALTER TABLE trusted_networks ADD COLUMN network_type TEXT NOT NULL DEFAULT 'Other'")
            if "approval_reason" not in columns:
                connection.execute("ALTER TABLE trusted_networks ADD COLUMN approval_reason TEXT DEFAULT ''")
            if "updated_at" not in columns:
                connection.execute("ALTER TABLE trusted_networks ADD COLUMN updated_at TEXT DEFAULT ''")
            connection.execute("UPDATE trusted_networks SET updated_at = added_at WHERE updated_at IS NULL OR updated_at = ''")

    def _create_indexes(self):
        with self.connect() as connection:
            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_detected_bssid
                ON detected_aps(bssid)
            """)
            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_detected_time
                ON detected_aps(detected_at)
            """)
            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_alert_bssid_status
                ON alerts(bssid, status)
            """)

    def _remove_duplicate_detected_aps(self):
        """
        Keep the newest detected_aps row for each BSSID.
        This table represents the latest known state of each AP,
        not a separate row for every scan.
        """
        with self.connect() as connection:
            connection.execute("""
                DELETE FROM detected_aps
                WHERE id NOT IN (
                    SELECT MAX(id)
                    FROM detected_aps
                    WHERE TRIM(COALESCE(bssid, '')) <> ''
                    GROUP BY UPPER(TRIM(bssid))
                )
                AND TRIM(COALESCE(bssid, '')) <> ''
            """)

    # ======================================================
    # TRUSTED NETWORKS
    # ======================================================

    def add_trusted_network(self, ssid, bssid, description="", network_type="Other", approval_reason=""):
        bssid = self._normalize_bssid(bssid)
        if not ssid or not bssid:
            return False

        now = self._now()
        try:
            with self.connect() as connection:
                connection.execute("""
                    INSERT INTO trusted_networks
                    (ssid, bssid, description, network_type, approval_reason, added_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (ssid.strip(), bssid, description.strip(), network_type, approval_reason.strip(), now, now))
            return True
        except sqlite3.IntegrityError:
            return False

    def get_trusted_networks(self):
        with self.connect() as connection:
            return connection.execute("""
                SELECT *
                FROM trusted_networks
                ORDER BY ssid COLLATE NOCASE
            """).fetchall()

    def get_trusted_network_by_id(self, network_id):
        with self.connect() as connection:
            return connection.execute("""
                SELECT *
                FROM trusted_networks
                WHERE id = ?
            """, (network_id,)).fetchone()

    def is_trusted(self, bssid):
        bssid = self._normalize_bssid(bssid)
        if not bssid:
            return False

        with self.connect() as connection:
            result = connection.execute("""
                SELECT id
                FROM trusted_networks
                WHERE UPPER(TRIM(bssid)) = ?
                LIMIT 1
            """, (bssid,)).fetchone()
        return result is not None

    def update_trusted_network(self, network_id, ssid, bssid, description="", network_type="Other", approval_reason=""):
        bssid = self._normalize_bssid(bssid)
        if not ssid or not bssid:
            return False
        try:
            with self.connect() as connection:
                cursor = connection.execute("""
                    UPDATE trusted_networks
                    SET ssid = ?, bssid = ?, description = ?, network_type = ?,
                        approval_reason = ?, updated_at = ?
                    WHERE id = ?
                """, (ssid.strip(), bssid, description.strip(), network_type, approval_reason.strip(), self._now(), network_id))
                return cursor.rowcount > 0
        except sqlite3.IntegrityError:
            return False

    def remove_trusted_network(self, bssid):
        bssid = self._normalize_bssid(bssid)
        with self.connect() as connection:
            cursor = connection.execute("""
                DELETE FROM trusted_networks
                WHERE UPPER(TRIM(bssid)) = ?
            """, (bssid,))
            return cursor.rowcount > 0

    # ======================================================
    # DETECTED ACCESS POINTS
    # ======================================================

    def save_detected_ap(
        self, ssid, bssid, signal, channel,
        authentication, encryption, status
    ):
        """
        Insert a new AP once. On later scans, update its existing row.
        This prevents one database row being created on every scan.
        """
        normalized_bssid = self._normalize_bssid(bssid)
        if not normalized_bssid:
            return None

        detected_at = self._now()

        with self.connect() as connection:
            existing = connection.execute("""
                SELECT id
                FROM detected_aps
                WHERE UPPER(TRIM(bssid)) = ?
                ORDER BY id DESC
                LIMIT 1
            """, (normalized_bssid,)).fetchone()

            values = (
                ssid or "Hidden Network",
                normalized_bssid,
                signal,
                channel,
                authentication,
                encryption,
                status,
                detected_at
            )

            if existing:
                record_id = existing["id"]
                connection.execute("""
                    UPDATE detected_aps
                    SET ssid = ?, bssid = ?, signal = ?, channel = ?,
                        authentication = ?, encryption = ?, status = ?,
                        detected_at = ?
                    WHERE id = ?
                """, values + (record_id,))

                # Remove any older duplicates for this same BSSID.
                connection.execute("""
                    DELETE FROM detected_aps
                    WHERE UPPER(TRIM(bssid)) = ? AND id <> ?
                """, (normalized_bssid, record_id))
                return record_id

            cursor = connection.execute("""
                INSERT INTO detected_aps
                (
                    ssid, bssid, signal, channel,
                    authentication, encryption, status, detected_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, values)
            return cursor.lastrowid

    def get_detected_aps(self):
        with self.connect() as connection:
            return connection.execute("""
                SELECT *
                FROM detected_aps
                ORDER BY id DESC
            """).fetchall()

    def get_detected_ap_count(self):
        with self.connect() as connection:
            result = connection.execute("""
                SELECT COUNT(*) AS total
                FROM detected_aps
            """).fetchone()
            return result["total"]

    def get_detected_ap_by_id(self, record_id):
        with self.connect() as connection:
            return connection.execute("""
                SELECT *
                FROM detected_aps
                WHERE id = ?
            """, (record_id,)).fetchone()

    def delete_detected_ap(self, record_id):
        """Delete one AP record; this does not disconnect or block the AP."""
        with self.connect() as connection:
            cursor = connection.execute("""
                DELETE FROM detected_aps
                WHERE id = ?
            """, (record_id,))
            return cursor.rowcount > 0

    # ======================================================
    # ALERTS
    # ======================================================

    def create_alert(self, ssid, bssid, signal, alert_type, message):
        """
        Avoid creating a new unresolved alert for the same BSSID
        on every scan. A new alert can be created after the old one
        has been resolved.
        """
        normalized_bssid = self._normalize_bssid(bssid)
        if not normalized_bssid:
            return None

        with self.connect() as connection:
            existing = connection.execute("""
                SELECT id
                FROM alerts
                WHERE UPPER(TRIM(bssid)) = ?
                  AND status = 'New'
                  AND alert_type = ?
                ORDER BY id DESC
                LIMIT 1
            """, (normalized_bssid, alert_type)).fetchone()

            if existing:
                connection.execute("""
                    UPDATE alerts
                    SET ssid = ?, signal = ?, message = ?
                    WHERE id = ?
                """, (ssid, signal, message, existing["id"]))
                return existing["id"]

            cursor = connection.execute("""
                INSERT INTO alerts
                (
                    ssid, bssid, signal, alert_type,
                    message, created_at, status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                ssid or "Hidden Network",
                normalized_bssid,
                signal,
                alert_type,
                message,
                self._now(),
                "New"
            ))
            return cursor.lastrowid

    def get_alerts(self):
        with self.connect() as connection:
            return connection.execute("""
                SELECT *
                FROM alerts
                ORDER BY id DESC
            """).fetchall()

    def close_alert(self, alert_id):
        with self.connect() as connection:
            cursor = connection.execute("""
                UPDATE alerts
                SET status = ?
                WHERE id = ?
            """, ("Resolved", alert_id))
            return cursor.rowcount > 0

    def reopen_alert(self, alert_id):
        """Reopen a resolved alert by returning its status to New."""
        with self.connect() as connection:
            cursor = connection.execute("""
                UPDATE alerts
                SET status = ?
                WHERE id = ? AND status = ?
            """, ("New", alert_id, "Resolved"))
            return cursor.rowcount > 0


# ==========================================================
# DATABASE TEST
# ==========================================================

if __name__ == "__main__":
    database = Database()
    print("Database created successfully.")
    print(f"Database location: {database.database_path}")
    print("Tables ready: trusted_networks, detected_aps, alerts")
    print(f"Unique detected AP records: {database.get_detected_ap_count()}")

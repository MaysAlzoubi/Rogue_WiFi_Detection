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

        self.database_path = database_path

        self.create_tables()

    # ======================================================
    # CONNECTION
    # ======================================================

    def connect(self):

        connection = sqlite3.connect(
            self.database_path
        )

        connection.row_factory = sqlite3.Row

        return connection

    # ======================================================
    # CREATE TABLES
    # ======================================================

    def create_tables(self):

        connection = self.connect()

        cursor = connection.cursor()

        # --------------------------------------------------
        # TRUSTED NETWORKS
        # --------------------------------------------------

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trusted_networks (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                ssid TEXT NOT NULL,

                bssid TEXT NOT NULL UNIQUE,

                description TEXT,

                added_at TEXT NOT NULL

            )
        """)

        # --------------------------------------------------
        # DETECTED ACCESS POINTS
        # --------------------------------------------------

        cursor.execute("""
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

        # --------------------------------------------------
        # ALERTS
        # --------------------------------------------------

        cursor.execute("""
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

        connection.commit()

        connection.close()

    # ======================================================
    # ADD TRUSTED NETWORK
    # ======================================================

    def add_trusted_network(
        self,
        ssid,
        bssid,
        description=""
    ):

        connection = self.connect()

        cursor = connection.cursor()

        try:

            cursor.execute("""
                INSERT INTO trusted_networks
                (
                    ssid,
                    bssid,
                    description,
                    added_at
                )
                VALUES (?, ?, ?, ?)
            """, (
                ssid,
                bssid.upper(),
                description,
                datetime.now().isoformat(
                    timespec="seconds"
                )
            ))

            connection.commit()

            return True

        except sqlite3.IntegrityError:

            return False

        finally:

            connection.close()

    # ======================================================
    # GET TRUSTED NETWORKS
    # ======================================================

    def get_trusted_networks(self):

        connection = self.connect()

        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM trusted_networks
            ORDER BY ssid
        """)

        networks = cursor.fetchall()

        connection.close()

        return networks

    # ======================================================
    # CHECK IF AP IS TRUSTED
    # ======================================================

    def is_trusted(self, bssid):

        connection = self.connect()

        cursor = connection.cursor()

        cursor.execute("""
            SELECT id
            FROM trusted_networks
            WHERE UPPER(bssid) = ?
        """, (
            bssid.upper(),
        ))

        result = cursor.fetchone()

        connection.close()

        return result is not None

    # ======================================================
    # REMOVE TRUSTED NETWORK
    # ======================================================

    def remove_trusted_network(self, bssid):

        connection = self.connect()

        cursor = connection.cursor()

        cursor.execute("""
            DELETE FROM trusted_networks
            WHERE UPPER(bssid) = ?
        """, (
            bssid.upper(),
        ))

        deleted = cursor.rowcount > 0

        connection.commit()

        connection.close()

        return deleted

    # ======================================================
    # SAVE DETECTED AP
    # ======================================================

    def save_detected_ap(
        self,
        ssid,
        bssid,
        signal,
        channel,
        authentication,
        encryption,
        status
    ):

        connection = self.connect()

        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO detected_aps
            (
                ssid,
                bssid,
                signal,
                channel,
                authentication,
                encryption,
                status,
                detected_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            ssid,
            bssid.upper(),
            signal,
            channel,
            authentication,
            encryption,
            status,
            datetime.now().isoformat(
                timespec="seconds"
            )
        ))

        connection.commit()

        connection.close()

    # ======================================================
    # GET DETECTED ACCESS POINTS
    # ======================================================

    def get_detected_aps(self):

        connection = self.connect()

        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM detected_aps
            ORDER BY id DESC
        """)

        access_points = cursor.fetchall()

        connection.close()

        return access_points

    # ======================================================
    # CREATE ALERT
    # ======================================================

    def create_alert(
        self,
        ssid,
        bssid,
        signal,
        alert_type,
        message
    ):

        connection = self.connect()

        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO alerts
            (
                ssid,
                bssid,
                signal,
                alert_type,
                message,
                created_at,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            ssid,
            bssid.upper(),
            signal,
            alert_type,
            message,
            datetime.now().isoformat(
                timespec="seconds"
            ),
            "New"
        ))

        connection.commit()

        connection.close()

    # ======================================================
    # GET ALERTS
    # ======================================================

    def get_alerts(self):

        connection = self.connect()

        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM alerts
            ORDER BY id DESC
        """)

        alerts = cursor.fetchall()

        connection.close()

        return alerts

    # ======================================================
    # CLOSE ALERT
    # ======================================================

    def close_alert(self, alert_id):

        connection = self.connect()

        cursor = connection.cursor()

        cursor.execute("""
            UPDATE alerts
            SET status = ?
            WHERE id = ?
        """, (
            "Resolved",
            alert_id
        ))

        connection.commit()

        connection.close()


# ==========================================================
# DATABASE TEST
# ==========================================================

if __name__ == "__main__":

    print()
    print("=" * 60)
    print("       ROGUE Wi-Fi DETECTION SYSTEM")
    print("              Database Test")
    print("=" * 60)
    print()

    database = Database()

    print(
        "Database created successfully."
    )

    print()

    print(
        "Database location:"
    )

    print(
        database.database_path
    )

    print()

    print(
        "Tables created:"
    )

    print(
        "1. trusted_networks"
    )

    print(
        "2. detected_aps"
    )

    print(
        "3. alerts"
    )

    print()

    print(
        "SQLite database is ready."
    )

    print("=" * 60)
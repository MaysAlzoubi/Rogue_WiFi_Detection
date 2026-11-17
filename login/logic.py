import sqlite3
import hashlib
import secrets
from pathlib import Path


class LoginController:
    """Handles the administrator account stored in a local SQLite database."""

    def __init__(self):
        self.db_path = Path(__file__).resolve().parent.parent / "login_credentials.db"
        self._initialize_database()

    def _connect(self):
        return sqlite3.connect(str(self.db_path))

    def _hash_password(self, password, salt=None):
        if salt is None:
            salt = secrets.token_bytes(16)
        password_hash = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, 200000
        )
        return salt.hex(), password_hash.hex()

    def _initialize_database(self):
        with self._connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS admin_account (
                    id INTEGER PRIMARY KEY,
                    username TEXT NOT NULL,
                    password_salt TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    recovery_hash TEXT NOT NULL
                )
            """)
            account = connection.execute(
                "SELECT id FROM admin_account WHERE id = 1"
            ).fetchone()
            if account is None:
                salt, password_hash = self._hash_password("admin123")
                recovery_hash = hashlib.sha256(
                    b"ADMIN-RESET-2026"
                ).hexdigest()
                connection.execute("""
                    INSERT INTO admin_account
                    (id, username, password_salt, password_hash, recovery_hash)
                    VALUES (1, ?, ?, ?, ?)
                """, ("admin", salt, password_hash, recovery_hash))

    def get_username(self):
        with self._connect() as connection:
            row = connection.execute(
                "SELECT username FROM admin_account WHERE id = 1"
            ).fetchone()
        return row[0] if row else None

    def _verify_password(self, entered_password, salt_hex, stored_hash):
        _, entered_hash = self._hash_password(
            entered_password, bytes.fromhex(salt_hex)
        )
        return secrets.compare_digest(entered_hash, stored_hash)

    def authenticate(self, username, password):
        with self._connect() as connection:
            account = connection.execute("""
                SELECT username, password_salt, password_hash
                FROM admin_account WHERE id = 1
            """).fetchone()
        if not account:
            return False
        stored_username, salt, stored_hash = account
        return (
            secrets.compare_digest(username, stored_username)
            and self._verify_password(password, salt, stored_hash)
        )

    def change_credentials(self, current_password, new_username=None, new_password=None):
        """Change username and/or password after verifying the current password."""
        new_username = new_username.strip() if new_username is not None else None
        if new_username == "":
            return False, "Username cannot be empty."
        if new_password is not None and len(new_password) < 8:
            return False, "New password must contain at least 8 characters."
        if new_username is None and new_password is None:
            return False, "Enter a new username or a new password."

        with self._connect() as connection:
            account = connection.execute("""
                SELECT password_salt, password_hash
                FROM admin_account WHERE id = 1
            """).fetchone()
            if not account:
                return False, "Administrator account was not found."
            if not self._verify_password(current_password, account[0], account[1]):
                return False, "Current password is incorrect."

            updates = []
            values = []
            if new_username is not None:
                updates.append("username = ?")
                values.append(new_username)
            if new_password is not None:
                salt, password_hash = self._hash_password(new_password)
                updates.extend(["password_salt = ?", "password_hash = ?"])
                values.extend([salt, password_hash])
            values.append(1)
            connection.execute(
                f"UPDATE admin_account SET {', '.join(updates)} WHERE id = ?",
                values,
            )
        return True, "Administrator account updated successfully."

    def reset_password(self, recovery_code, new_password):
        if len(new_password) < 8:
            return False
        entered_recovery_hash = hashlib.sha256(
            recovery_code.encode("utf-8")
        ).hexdigest()
        with self._connect() as connection:
            account = connection.execute(
                "SELECT recovery_hash FROM admin_account WHERE id = 1"
            ).fetchone()
            if not account or not secrets.compare_digest(
                entered_recovery_hash, account[0]
            ):
                return False
            salt, password_hash = self._hash_password(new_password)
            connection.execute("""
                UPDATE admin_account
                SET password_salt = ?, password_hash = ?
                WHERE id = 1
            """, (salt, password_hash))
        return True

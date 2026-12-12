"""
Reset and seed user accounts in the root memora.db SQLite database so that
only the configured SEED_ACCOUNTS remain, while preserving and transferring
all existing decks, notetypes, notes, cards, and study history to 'demo'.
"""

import sqlite3
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

# Add backend directory to sys.path so app modules can be imported
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.security import hash_password

DB_PATH = BACKEND_DIR.parent / "memora.db"

SEED_ACCOUNTS = [
    {
        "username": "demo",
        "email": "demo@gmail.com",
        "legacy_emails": ["demo@gmail.com", "demo@memora.local"],
        "password": "Demo@123",
        "display_name": "Demo Scholar",
        "role": "user",
    },
    {
        "username": "admin",
        "email": "admin@gmail.com",
        "legacy_emails": ["admin@gmail.com", "admin@memora.local"],
        "password": "Admin@123",
        "display_name": "System Admin",
        "role": "admin",
    },
]

DEFAULT_BASIC_CSS = (
    ".card {\n"
    "  font-family: arial;\n"
    "  font-size: 20px;\n"
    "  text-align: center;\n"
    "  color: black;\n"
    "  background-color: white;\n"
    "}\n"
)


def _get_table_columns(cursor: sqlite3.Cursor, table_name: str) -> set[str]:
    """Return the set of column names for a SQLite table."""
    cursor.execute(f"PRAGMA table_info({table_name});")
    return {row["name"] for row in cursor.fetchall()}


def _ensure_starter_workspace(cursor: sqlite3.Cursor, user_id: str, now_str: str) -> None:
    """Create a starter 'Default' deck and 'Basic' notetype if the user has none."""
    cursor.execute("SELECT COUNT(*) FROM decks WHERE user_id = ?;", (user_id,))
    if (cursor.fetchone()[0] or 0) == 0:
        deck_cols = _get_table_columns(cursor, "decks")
        cols = ["id", "user_id", "name", "description"]
        vals: list[object] = [
            int(str(uuid.uuid4().int)[:13]),
            user_id,
            "Default",
            "Default starter flashcard deck",
        ]
        if "is_collapsed" in deck_cols:
            cols.append("is_collapsed")
            vals.append(0)
        if "created_at" in deck_cols:
            cols.append("created_at")
            vals.append(now_str)
        if "updated_at" in deck_cols:
            cols.append("updated_at")
            vals.append(now_str)

        placeholders = ", ".join("?" for _ in cols)
        cursor.execute(
            f"INSERT INTO decks ({', '.join(cols)}) VALUES ({placeholders});",
            vals,
        )

    cursor.execute("SELECT COUNT(*) FROM notetypes WHERE user_id = ?;", (user_id,))
    if (cursor.fetchone()[0] or 0) == 0:
        nt_cols = _get_table_columns(cursor, "notetypes")
        notetype_id = int(str(uuid.uuid4().int)[:13])
        cols = ["id", "user_id", "name", "css"]
        vals = [notetype_id, user_id, "Basic", DEFAULT_BASIC_CSS]
        if "created_at" in nt_cols:
            cols.append("created_at")
            vals.append(now_str)
        if "updated_at" in nt_cols:
            cols.append("updated_at")
            vals.append(now_str)

        placeholders = ", ".join("?" for _ in cols)
        cursor.execute(
            f"INSERT INTO notetypes ({', '.join(cols)}) VALUES ({placeholders});",
            vals,
        )
        cursor.execute(
            "INSERT INTO notetype_fields (notetype_id, name, ord) VALUES (?, 'Front', 0);",
            (notetype_id,),
        )
        cursor.execute(
            "INSERT INTO notetype_fields (notetype_id, name, ord) VALUES (?, 'Back', 1);",
            (notetype_id,),
        )
        cursor.execute(
            """
            INSERT INTO notetype_templates (notetype_id, name, ord, qfmt, afmt)
            VALUES (?, 'Card 1', 0, '{{Front}}', '{{FrontSide}}\n\n<hr id=answer>\n\n{{Back}}');
            """,
            (notetype_id,),
        )


def seed_users() -> None:
    if not DB_PATH.exists():
        print(f"[ERROR] Database file not found at: {DB_PATH}")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cursor = conn.cursor()
        cursor.execute("PRAGMA foreign_keys = ON;")

        now_str = datetime.now(timezone.utc).replace(tzinfo=None).isoformat(sep=" ")
        kept_user_ids: dict[str, str] = {}

        # 1. Upsert the two canonical seed accounts (demo and admin)
        for account in SEED_ACCOUNTS:
            lookup_emails = [e.lower() for e in account["legacy_emails"]]
            placeholders = ", ".join("?" for _ in lookup_emails)
            cursor.execute(
                f"""
                SELECT id FROM users
                WHERE lower(username) = ? OR lower(email) IN ({placeholders})
                LIMIT 1;
                """,
                [account["username"].lower(), *lookup_emails],
            )
            existing = cursor.fetchone()
            hashed_pw = hash_password(account["password"])

            if existing:
                user_id = existing["id"]
                cursor.execute(
                    """
                    UPDATE users
                    SET username = ?,
                        email = ?,
                        password_hash = ?,
                        display_name = ?,
                        role = ?,
                        google_id = NULL,
                        updated_at = ?
                    WHERE id = ?;
                    """,
                    (
                        account["username"],
                        account["email"],
                        hashed_pw,
                        account["display_name"],
                        account["role"],
                        now_str,
                        user_id,
                    ),
                )
                print(
                    f"[INFO] Updated seed account '{account['username']}' "
                    f"(email: {account['email']}, password: {account['password']})."
                )
            else:
                user_id = str(uuid.uuid4())
                cursor.execute(
                    """
                    INSERT INTO users (
                        id, username, email, password_hash, display_name,
                        role, xp, streak_days, daily_goal, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 0, 0, 50, ?, ?);
                    """,
                    (
                        user_id,
                        account["username"],
                        account["email"],
                        hashed_pw,
                        account["display_name"],
                        account["role"],
                        now_str,
                        now_str,
                    ),
                )
                print(
                    f"[INFO] Created seed account '{account['username']}' "
                    f"(email: {account['email']}, password: {account['password']})."
                )

            kept_user_ids[account["username"]] = user_id

        demo_user_id = kept_user_ids["demo"]
        admin_user_id = kept_user_ids["admin"]
        keep_tuple = (demo_user_id, admin_user_id)

        # 2. Reassign all existing user-owned records from legacy accounts to 'demo'
        cursor.execute("SELECT name FROM sqlite_master WHERE type = 'table';")
        table_names = [row["name"] for row in cursor.fetchall()]

        for table in table_names:
            if table in ("users", "sqlite_sequence"):
                continue
            columns = _get_table_columns(cursor, table)
            if "user_id" in columns:
                cursor.execute(
                    f"UPDATE {table} SET user_id = ? WHERE user_id NOT IN (?, ?);",
                    (demo_user_id, *keep_tuple),
                )
                if cursor.rowcount > 0:
                    print(f"[INFO] Reassigned {cursor.rowcount} row(s) in '{table}' to 'demo'.")

        # 3. Delete all non-seed user rows so only demo and admin remain
        cursor.execute(
            "DELETE FROM users WHERE id NOT IN (?, ?);",
            keep_tuple,
        )
        print(f"[INFO] Removed {cursor.rowcount} non-seed user account(s).")

        # 4. Ensure both demo and admin have at least one starter deck and Basic notetype
        _ensure_starter_workspace(cursor, demo_user_id, now_str)
        _ensure_starter_workspace(cursor, admin_user_id, now_str)

        conn.commit()
        print("[SUCCESS] Database now contains strictly 2 accounts: 'demo' and 'admin'.")
    except sqlite3.Error as exc:
        conn.rollback()
        print(f"[ERROR] Failed to reset and seed users: {exc}")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    seed_users()
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path("koinkilat.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                username TEXT NOT NULL,
                department TEXT NOT NULL CHECK (department IN ('programmer', 'product')),
                game_or_order TEXT NOT NULL DEFAULT '-',
                question TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'in_progress', 'resolved')),
                resolution_note TEXT NOT NULL DEFAULT '-',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        conn.commit()


def create_ticket(
    user_id: str,
    username: str,
    department: str,
    question: str,
    game_or_order: str = "-",
) -> int:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    clean_dept = department.strip().lower()
    clean_order = game_or_order.strip() if game_or_order and game_or_order.strip() else "-"
    clean_question = question.strip()

    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO tickets (
                user_id, username, department, game_or_order,
                question, status, resolution_note, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, 'open', '-', ?, ?)
            """,
            (
                str(user_id),
                str(username),
                clean_dept,
                clean_order,
                clean_question,
                now,
                now,
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)


def list_tickets(
    status: str | None = None,
    department: str | None = None,
    limit: int = 10,
) -> list[dict]:
    query = "SELECT * FROM tickets WHERE 1=1"
    params: list[object] = []

    if status:
        query += " AND status = ?"
        params.append(status.strip().lower())

    if department:
        query += " AND department = ?"
        params.append(department.strip().lower())

    query += " ORDER BY id DESC LIMIT ?"
    params.append(limit)

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def update_ticket_status(
    ticket_id: int,
    status: str,
    resolution_note: str | None = None,
) -> bool:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    clean_status = status.strip().lower()

    with get_connection() as conn:
        if resolution_note is not None:
            cursor = conn.execute(
                """
                UPDATE tickets
                SET status = ?, resolution_note = ?, updated_at = ?
                WHERE id = ?
                """,
                (clean_status, resolution_note.strip() or "-", now, ticket_id),
            )
        else:
            cursor = conn.execute(
                """
                UPDATE tickets
                SET status = ?, updated_at = ?
                WHERE id = ?
                """,
                (clean_status, now, ticket_id),
            )
        conn.commit()
        return cursor.rowcount > 0


if __name__ == "__main__":
    init_db()
    print("Database initialized successfully.")
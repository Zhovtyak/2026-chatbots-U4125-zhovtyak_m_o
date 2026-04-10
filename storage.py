from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass
class StoredItem:
    item_id: int
    text: str
    created_at: str
    done: bool = False


class SQLiteStorage:
    """Simple SQLite storage isolated from bot logic."""

    def __init__(self, filepath: str = "data/storage.db") -> None:
        self.filepath = Path(filepath)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.filepath)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        self.filepath.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id INTEGER NOT NULL,
                    category TEXT NOT NULL,
                    local_id INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    done INTEGER NOT NULL DEFAULT 0,
                    UNIQUE(chat_id, category, local_id)
                )
                """
            )
            conn.commit()

    def _next_local_id(self, conn: sqlite3.Connection, chat_id: int, category: str) -> int:
        row = conn.execute(
            """
            SELECT COALESCE(MAX(local_id), 0) + 1 AS next_id
            FROM items
            WHERE chat_id = ? AND category = ?
            """,
            (chat_id, category),
        ).fetchone()
        return int(row["next_id"])

    def _row_to_item(self, row: sqlite3.Row) -> StoredItem:
        return StoredItem(
            item_id=int(row["local_id"]),
            text=row["text"],
            created_at=row["created_at"],
            done=bool(row["done"]),
        )

    def add_item(self, chat_id: int, category: str, text: str) -> StoredItem:
        created_at = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            local_id = self._next_local_id(conn, chat_id, category)
            conn.execute(
                """
                INSERT INTO items (chat_id, category, local_id, text, created_at, done)
                VALUES (?, ?, ?, ?, ?, 0)
                """,
                (chat_id, category, local_id, text, created_at),
            )
            conn.commit()

        return StoredItem(item_id=local_id, text=text, created_at=created_at, done=False)

    def list_category(self, chat_id: int, category: str) -> list[StoredItem]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT local_id, text, created_at, done
                FROM items
                WHERE chat_id = ? AND category = ?
                ORDER BY local_id ASC
                """,
                (chat_id, category),
            ).fetchall()
        return [self._row_to_item(row) for row in rows]

    def summary(self, chat_id: int) -> dict[str, list[StoredItem]]:
        return {
            "tasks": self.list_category(chat_id, "tasks"),
            "notes": self.list_category(chat_id, "notes"),
            "events": self.list_category(chat_id, "events"),
            "reminders": self.list_category(chat_id, "reminders"),
        }

    def complete_task(self, chat_id: int, item_id: int) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT local_id
                FROM items
                WHERE chat_id = ? AND category = 'tasks' AND local_id = ?
                """,
                (chat_id, item_id),
            ).fetchone()
            if row is None:
                return False

            conn.execute(
                """
                UPDATE items
                SET done = 1
                WHERE chat_id = ? AND category = 'tasks' AND local_id = ?
                """,
                (chat_id, item_id),
            )
            conn.commit()
            return True

    def clear_user_data(self, chat_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM items WHERE chat_id = ?", (chat_id,))
            conn.commit()


# Backward-compatible alias for previous class name.
JsonStorage = SQLiteStorage

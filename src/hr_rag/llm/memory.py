from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hr_rag.schemas import Citation, MessageRecord, SessionSummary


class SessionMemoryStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        with self._lock, self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY, user_email TEXT NOT NULL,
                    title TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    message_id TEXT PRIMARY KEY, session_id TEXT NOT NULL, role TEXT NOT NULL,
                    content TEXT NOT NULL, citations_json TEXT NOT NULL DEFAULT '[]',
                    metadata_json TEXT NOT NULL DEFAULT '{}', feedback TEXT, feedback_comment TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, created_at);
                """
            )

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def ensure_session(self, session_id: str | None, user_email: str, first_message: str) -> str:
        sid, now = session_id or str(uuid.uuid4()), datetime.now(UTC).isoformat()
        clean = first_message.strip()
        title = (clean[:56] + "...") if len(clean) > 56 else (clean or "New Chat")
        with self._lock, self._conn() as conn:
            row = conn.execute("SELECT user_email FROM sessions WHERE session_id = ?", (sid,)).fetchone()
            if row is None or row["user_email"] != user_email:
                if row is not None:
                    sid = str(uuid.uuid4())
                conn.execute("INSERT INTO sessions VALUES (?, ?, ?, ?, ?)", (sid, user_email, title, now, now))
            else:
                conn.execute("UPDATE sessions SET updated_at = ? WHERE session_id = ?", (now, sid))
        return sid

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        citations: list[Citation] | None = None,
        metadata: dict[str, Any] | None = None,
        message_id: str | None = None,
    ) -> MessageRecord:
        mid, now = message_id or str(uuid.uuid4()), datetime.now(UTC).isoformat()
        with self._lock, self._conn() as conn:
            conn.execute(
                "INSERT INTO messages (message_id, session_id, role, content, citations_json, metadata_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (mid, session_id, role, content, json.dumps([c.model_dump() for c in (citations or [])]), json.dumps(metadata or {}), now),
            )
            conn.execute("UPDATE sessions SET updated_at = ? WHERE session_id = ?", (now, session_id))
        return MessageRecord(message_id=mid, role=role, content=content, citations=citations or [], metadata=metadata or {}, created_at=now)  # type: ignore[arg-type]

    def get_history_for_llm(self, session_id: str, max_turns: int = 6) -> list[dict[str, str]]:
        with self._lock, self._conn() as conn:
            rows = conn.execute("SELECT role, content FROM messages WHERE session_id = ? ORDER BY created_at DESC LIMIT ?", (session_id, max_turns * 2)).fetchall()
        return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

    def get_messages(self, session_id: str, user_email: str) -> list[MessageRecord] | None:
        with self._lock, self._conn() as conn:
            if not conn.execute("SELECT 1 FROM sessions WHERE session_id = ? AND user_email = ?", (session_id, user_email)).fetchone():
                return None
            rows = conn.execute("SELECT * FROM messages WHERE session_id = ? ORDER BY created_at ASC", (session_id,)).fetchall()
        return [
            MessageRecord(
                message_id=r["message_id"],
                role=r["role"],
                content=r["content"],
                citations=[Citation.model_validate(c) for c in json.loads(r["citations_json"])],
                metadata=json.loads(r["metadata_json"]),
                feedback=r["feedback"],
                created_at=r["created_at"],
            )
            for r in rows
        ]

    def list_sessions(self, user_email: str) -> list[SessionSummary]:
        with self._lock, self._conn() as conn:
            rows = conn.execute(
                "SELECT s.session_id, s.title, s.updated_at, COUNT(m.message_id) AS n FROM sessions s LEFT JOIN messages m ON m.session_id = s.session_id WHERE s.user_email = ? GROUP BY s.session_id ORDER BY s.updated_at DESC LIMIT 50",
                (user_email,),
            ).fetchall()
        return [SessionSummary(session_id=r["session_id"], title=r["title"], message_count=int(r["n"]), updated_at=r["updated_at"]) for r in rows]

    def delete_session(self, session_id: str, user_email: str) -> bool:
        with self._lock, self._conn() as conn:
            cur = conn.execute("DELETE FROM sessions WHERE session_id = ? AND user_email = ?", (session_id, user_email))
            conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            return cur.rowcount > 0

    def save_feedback(self, session_id: str, message_id: str, user_email: str, rating: str, comment: str = "") -> bool:
        with self._lock, self._conn() as conn:
            if not conn.execute("SELECT 1 FROM sessions WHERE session_id = ? AND user_email = ?", (session_id, user_email)).fetchone():
                return False
            return conn.execute("UPDATE messages SET feedback = ?, feedback_comment = ? WHERE message_id = ? AND session_id = ?", (rating, comment[:500], message_id, session_id)).rowcount > 0

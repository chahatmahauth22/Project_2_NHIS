"""
database/db_manager.py - SQLite connection with safe start-up (Phase 5)

* Creates the schema on first run.
* If the database file is corrupted it is renamed to *.corrupt-<time> and a
  fresh database is created, so the app never crashes because of a bad file.
* If the file cannot be opened at all (read-only disk, bad permissions) it
  falls back to an in-memory database and sets `persistent = False` so the
  GUI can tell the user that history will not survive a restart.
"""
from __future__ import annotations

import logging
import os
import sqlite3
import time
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS history (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    expression TEXT NOT NULL,
    result     TEXT NOT NULL,
    mode       TEXT NOT NULL DEFAULT 'Standard',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_history_created ON history(created_at);
"""


def default_db_path() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or Path.home())
        return base / "NEXUS" / "nexus.db"
    return Path.home() / ".nexus" / "nexus.db"


class Database:
    def __init__(self, path: Optional[os.PathLike] = None):
        self.path = Path(path) if path else default_db_path()
        self.persistent = True
        self.recovered = False          # True if a corrupted file was replaced
        self.message = ""               # human-readable note for the status bar
        self.conn = self._open()

    # ------------------------------------------------------------------ open
    def _open(self) -> sqlite3.Connection:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            return self._connect_file()
        except sqlite3.DatabaseError:
            return self._recover()
        except (OSError, sqlite3.Error) as exc:
            log.warning("Database unavailable (%s) - using memory only", exc)
            return self._memory(f"History database unavailable ({exc.__class__.__name__}); "
                                "history will not be saved.")

    def _connect_file(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.path))
        try:
            conn.row_factory = sqlite3.Row
            if conn.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise sqlite3.DatabaseError("quick_check failed")
            conn.executescript(SCHEMA)
            conn.commit()
            return conn
        except sqlite3.DatabaseError:
            conn.close()
            raise

    def _recover(self) -> sqlite3.Connection:
        backup = self.path.with_name(f"{self.path.name}.corrupt-{int(time.time())}")
        try:
            os.replace(self.path, backup)
            conn = self._connect_file()
            self.recovered = True
            self.message = f"History database was damaged; a new one was created (old file kept as {backup.name})."
            return conn
        except (OSError, sqlite3.Error) as exc:
            log.warning("Could not recover database (%s)", exc)
            return self._memory("History database was damaged and could not be repaired; "
                                "history will not be saved.")

    def _memory(self, message: str) -> sqlite3.Connection:
        self.persistent = False
        self.message = message
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.executescript(SCHEMA)
        return conn

    # ------------------------------------------------------------------ use
    def execute(self, sql: str, params=()) -> sqlite3.Cursor:
        cur = self.conn.execute(sql, params)
        self.conn.commit()
        return cur

    def query(self, sql: str, params=()):
        return self.conn.execute(sql, params).fetchall()

    def close(self) -> None:
        try:
            self.conn.close()
        except sqlite3.Error:
            pass

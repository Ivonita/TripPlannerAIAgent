"""Suchverlauf: erstellte Reiserouten in einer SQLite-Datenbank speichern."""

import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from trip_planner.config import HISTORY_DB_PATH, HISTORY_LIST_LIMIT

# Ohne Benutzerkonten gehören alle Einträge diesem Nutzer. Mit einem
# Login wird hier die echte User-ID übergeben, die Tabelle bleibt gleich.
LOCAL_USER_ID = "local"

SCHEMA = """
CREATE TABLE IF NOT EXISTS searches (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     TEXT NOT NULL DEFAULT 'local',
    created_at  TEXT NOT NULL,
    updated_at  TEXT,
    destination TEXT NOT NULL,
    days        INTEGER NOT NULL,
    inputs      TEXT NOT NULL,
    plan        TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_searches_user ON searches (user_id);
"""


def to_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def now() -> str:
    return datetime.now().isoformat(timespec="minutes")


class SearchHistoryStore:
    """Liest und schreibt den Suchverlauf. Kennt keine Streamlit-Details."""

    def __init__(self, path: Path):
        self.path = path

    def connect(self) -> sqlite3.Connection:

        # Eine Verbindung pro Aufruf: Streamlit führt Reruns in
        # wechselnden Threads aus, und SQLite-Verbindungen sind an
        # ihren Thread gebunden
        self.path.parent.mkdir(parents=True, exist_ok=True)

        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.executescript(SCHEMA)

        return connection

    def add(self, plan: dict, user_id: str = LOCAL_USER_ID) -> int:
        inputs = plan["inputs"]

        # closing() schließt die Verbindung, "with connection" schreibt
        # die Transaktion fest oder rollt sie bei einem Fehler zurück
        with closing(self.connect()) as connection, connection:
            cursor = connection.execute(
                "INSERT INTO searches "
                "(user_id, created_at, destination, days, inputs, plan) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    user_id,
                    plan.get("created_at") or now(),
                    inputs["destination"],
                    inputs["days"],
                    to_json(inputs),
                    to_json(plan)
                )
            )

            return cursor.lastrowid

    def update_plan(self, entry_id: int, plan: dict, user_id: str = LOCAL_USER_ID) -> None:

        # Nach Anpassen oder Rückgängig: der Eintrag zeigt die neueste Version
        with closing(self.connect()) as connection, connection:
            connection.execute(
                "UPDATE searches SET plan = ?, updated_at = ? "
                "WHERE id = ? AND user_id = ?",
                (to_json(plan), now(), entry_id, user_id)
            )

    def list(self, user_id: str = LOCAL_USER_ID, limit: int = HISTORY_LIST_LIMIT) -> list[dict]:

        # Nur die Übersicht, ohne das große Plan-JSON
        with closing(self.connect()) as connection:
            rows = connection.execute(
                "SELECT id, created_at, updated_at, destination, days, inputs "
                "FROM searches WHERE user_id = ? ORDER BY id DESC LIMIT ?",
                (user_id, limit)
            ).fetchall()

        entries = []

        for row in rows:
            try:
                inputs = json.loads(row["inputs"])
            except json.JSONDecodeError:
                inputs = {}

            entries.append({
                **dict(row),
                "inputs": inputs if isinstance(inputs, dict) else {}
            })

        return entries

    def get_plan(self, entry_id: int, user_id: str = LOCAL_USER_ID) -> dict | None:
        with closing(self.connect()) as connection:
            row = connection.execute(
                "SELECT plan FROM searches WHERE id = ? AND user_id = ?",
                (entry_id, user_id)
            ).fetchone()

        if row is None:
            return None

        try:
            plan = json.loads(row["plan"])
        except json.JSONDecodeError:
            return None

        return plan if isinstance(plan, dict) else None

    def delete(self, entry_id: int, user_id: str = LOCAL_USER_ID) -> None:
        with closing(self.connect()) as connection, connection:
            connection.execute(
                "DELETE FROM searches WHERE id = ? AND user_id = ?",
                (entry_id, user_id)
            )


# Gemeinsame Instanz für die App
history_store = SearchHistoryStore(HISTORY_DB_PATH)

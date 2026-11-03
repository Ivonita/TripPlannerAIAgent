"""App-Zustand (Eingaben, Einstellungen, Reiseroute) als JSON-Datei speichern."""

import json
from pathlib import Path

from trip_planner.config import APP_STATE_PATH


class AppStateStore:
    """Liest und schreibt den App-Zustand. Kennt keine Streamlit-Details."""

    def __init__(self, path: Path):
        self.path = path

    def load(self) -> dict:
        try:
            with open(self.path, encoding="utf-8") as file:
                state = json.load(file)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

        # Eine Datei mit z. B. einer Liste statt eines Objekts gilt als leer
        return state if isinstance(state, dict) else {}

    def save(self, state: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)

        with open(self.path, "w", encoding="utf-8") as file:
            json.dump(state, file, ensure_ascii=False, indent=2, default=str)


app_state_store = AppStateStore(APP_STATE_PATH)

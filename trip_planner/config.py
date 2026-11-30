"""Zentrale Konfiguration: Pfade, externe Dienste, Limits und Standardwerte."""

import os
from pathlib import Path

from dotenv import load_dotenv

# Projektordner (eine Ebene über dem Paket trip_planner/)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"

# .env.local laden, bevor Werte daraus gelesen werden
load_dotenv(PROJECT_ROOT / ".env.local", override=True)

# Gespeicherter App-Zustand (überlebt Seiten-Reloads)
APP_STATE_PATH = DATA_DIR / "app_state.json"

# Nutzer-Feedback zu POIs (Daumen hoch/runter)
FEEDBACK_PATH = DATA_DIR / "feedback.jsonl"

# Suchverlauf: jede erstellte Reiseroute in einer SQLite-Datenbank
HISTORY_DB_PATH = DATA_DIR / "trips.db"

# So viele frühere Suchen zeigt die Seitenleiste
HISTORY_LIST_LIMIT = 20

FEEDBACK_WEIGHTS = {
    "up": 0.25,
    "down": -0.35
}

# Externe Dienste

# User-Agent mit Kontaktadresse, verlangt von Nominatim und Overpass
OSM_USER_AGENT = os.getenv(
    "OSM_USER_AGENT_LOCAL"
)

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OVERPASS_URL = "https://overpass-api.de/api/interpreter"

# Overpass ist oft ausgelastet und braucht dann 30 s und mehr
OVERPASS_TIMEOUT_S = 60

WIKIVOYAGE_API_URL = "https://de.wikivoyage.org/w/api.php"

# Zeitlimits: pro Modellaufruf und für den ganzen Agenten-Lauf
OPENAI_TIMEOUT_S = 60
AGENT_TIMEOUT_S = 180

# Einstellungen in der Seitenleiste
DEFAULT_MODEL = "gpt-6-luna"
MODEL_OPTIONS = [DEFAULT_MODEL, "gpt-4.1", "gpt-4.1-mini", "gpt-4o-mini"]
FAST_MODE_MAX_STEPS = 5

DEFAULT_SETTINGS = {
    "model": DEFAULT_MODEL,
    "fast_mode": True,
    "max_steps": 10,
    "timeout_s": AGENT_TIMEOUT_S
}

# Fast Mode: so oft darf jedes Tool höchstens laufen
FAST_MODE_TOOL_BUDGET = {
    "search_pois": 1,
    "retrieve_guides": 1
}

# Struktur der Reiseroute

DAY_BLOCKS = {
    "morning": "Vormittag",
    "afternoon": "Nachmittag",
    "evening": "Abend"
}

# Eingaben

INTEREST_LABELS = {
    "outdoors": "🌳 Natur & Outdoor",
    "food": "🍽️ Essen & Trinken",
    "family": "👨‍👩‍👧 Familie",
    "art": "🎨 Kunst",
    "shopping": "🛍️ Shopping"
}

PACE_OPTIONS = {
    "Entspannt": "höchstens 1 Stopp pro Block, viel freie Zeit",
    "Ausgewogen": "1 bis 2 Stopps pro Block",
    "Intensiv": "2 bis 3 Stopps pro Block, möglichst viel sehen"
}

DEFAULT_INPUTS = {
    "destination": "Berlin",
    "days": 2,
    "pace": "Ausgewogen",
    "interests": ["food", "art"],
    "constraints": ""
}

MAX_DAYS = 7
MAX_CONSTRAINTS_LENGTH = 500
MAX_REQUEST_LENGTH = 300

# Reiseroute anpassen: so viele ältere Versionen bleiben erhalten
MAX_HISTORY = 10

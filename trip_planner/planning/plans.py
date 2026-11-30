"""Neue Reiseroute erstellen und gespeicherte Reiserouten reparieren."""

from collections.abc import Callable
from datetime import datetime

from trip_planner.agent.response_parsing import normalize_itinerary
from trip_planner.agent.tool_state import ToolState
from trip_planner.agent.travel_agent import AgentSettings, TravelAgent
from trip_planner.errors import ServiceError
from trip_planner.geocoding import geocode_city
from trip_planner.planning.inputs import build_user_request
from trip_planner.planning.validation import validate_itinerary
from trip_planner.text_utils import make_city_key


def collect_sources(chunks: list[dict]) -> list[dict]:

    # Abgerufene Wikivoyage-Chunks nach Quelle gruppieren
    sources = {}

    for chunk in chunks:
        sources.setdefault(chunk["source"], []).append(chunk["text"])

    return [
        {"url": url, "excerpts": excerpts}
        for url, excerpts in sources.items()
    ]

def ensure_stops_or_raise(itinerary: dict, tool_state: ToolState) -> None:

    # Leere Route wegen ausgefallener POI-Suche nicht übernehmen: sonst
    # ersetzt sie die bisherige Route, und der Hinweis „wenig OSM-Daten“
    # wäre irreführend
    has_stops = any(
        day["blocks"].get(block)
        for day in itinerary.get("days", [])
        for block in day.get("blocks", {})
    )

    if has_stops:
        return

    errors = [
        entry.get("error", "")
        for entry in tool_state.trace
        if entry.get("tool") == "search_pois" and entry.get("status") == "error"
    ]

    if errors:
        raise ServiceError(
            f"Die POI-Suche ist fehlgeschlagen. {errors[-1]} "
            "Deine bisherige Reiseroute bleibt erhalten."
        )

# Agent ausführen


def generate_plan(
        inputs: dict,
        settings: AgentSettings,
        on_progress: Callable[[str], None] | None = None
) -> dict:

    # Neue Reiseroute: der Agent sucht Orte und plant alle Tage
    agent = TravelAgent(settings, on_progress=on_progress)
    result = agent.run(build_user_request(inputs), ToolState(days=inputs["days"]))

    if on_progress:
        on_progress("Reiseroute wird geprüft …")

    validation = validate_itinerary(result.answer, result.tool_state)

    tool_state = result.tool_state
    ensure_stops_or_raise(validation["itinerary"], tool_state)

    return {
        "created_at": datetime.now().isoformat(timespec="minutes"),
        "inputs": inputs,
        "itinerary": validation["itinerary"],
        "removed_stops": validation["removed_stops"],
        "duplicate_stops": validation["duplicate_stops"],
        "moved_stops": validation["moved_stops"],
        "sources": collect_sources(tool_state.chunks),
        "trace": tool_state.trace,
        "timing": tool_state.timing,
        "poi_count": len(tool_state.pois),
        **zone_data_for_plan(tool_state),
        "history": [],
        # Stadtname von Nominatim, damit Feedback und search_pois
        # denselben Schlüssel verwenden
        "city_key": make_city_key(
            tool_state.city_metadata.get("city") or inputs["destination"]
        )
    }


def plan_city_key(plan: dict) -> str:
    if plan.get("city_key"):
        return plan["city_key"]

    # Ältere Reiserouten: Stadtnamen wie in search_pois ermitteln
    try:
        return make_city_key(geocode_city(plan["inputs"]["destination"])["display_name"])
    except Exception:
        return make_city_key(plan["inputs"]["destination"])


def zone_data_for_plan(tool_state: ToolState) -> dict:

    # Alles, was eine spätere Anpassung braucht, um dieselben
    # POIs und Tageszonen wiederzuverwenden
    centers = tool_state.zone_centers

    return {
        "pois": tool_state.pois,
        "zone_centers": centers.tolist() if centers is not None else None,
        "lon_scale": tool_state.lon_scale
    }


def repair_plan(plan) -> dict | None:

    # Eine beschädigte Datei darf die App nicht zum Absturz bringen
    if not isinstance(plan, dict):
        return None

    itinerary = plan.get("itinerary")
    inputs = plan.get("inputs")

    if not isinstance(itinerary, dict) or not isinstance(itinerary.get("days"), list):
        return None

    if not isinstance(inputs, dict) or not {"destination", "days", "pace"} <= set(inputs):
        return None

    try:
        repaired = normalize_itinerary(itinerary)
    except Exception:
        return None

    # Felder, die render_plan erwartet, mit Standardwerten ergänzen
    return {
        "removed_stops": [],
        "sources": [],
        "trace": [],
        "poi_count": 0,
        # ID des Eintrags im Suchverlauf (None: nicht gespeichert)
        "history_id": None,
        **plan,
        "created_at": str(plan.get("created_at") or ""),
        "itinerary": repaired
    }

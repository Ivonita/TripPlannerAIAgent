"""Bestehende Reiseroute per Texteingabe anpassen (ganze Route oder ein Tag)."""

import copy
import json
from collections.abc import Callable
from datetime import datetime

import numpy as np

from trip_planner.agent.response_parsing import extract_json, normalize_itinerary
from trip_planner.agent.tool_state import ToolState
from trip_planner.agent.travel_agent import AgentSettings, TravelAgent
from trip_planner.config import DAY_BLOCKS, MAX_HISTORY
from trip_planner.planning.inputs import build_user_request
from trip_planner.planning.plans import (
    collect_sources,
    ensure_stops_or_raise,
    zone_data_for_plan,
)
from trip_planner.planning.validation import validate_itinerary
from trip_planner.text_utils import normalize_name


def tool_state_from_plan(plan: dict) -> ToolState:

    # Gespeicherte POIs und Tageszonen wiederverwenden, damit neue
    # Suchen in dieselben Zonen einsortiert werden
    tool_state = ToolState(days=plan["inputs"]["days"])

    if plan.get("pois"):
        tool_state.pois = copy.deepcopy(plan["pois"])
    else:
        # Ältere Reiserouten haben keine POI-Liste:
        # dann sind nur die eingeplanten Stopps gültig
        tool_state.pois = [
            {
                "poi_id": stop["poi_id"],
                "name": stop["name"],
                "category": stop.get("category", ""),
                "url": stop.get("url", ""),
                "lat": stop.get("lat"),
                "lon": stop.get("lon")
            }
            for day in plan["itinerary"]["days"]
            for block in DAY_BLOCKS
            for stop in day["blocks"].get(block, [])
        ]

    if plan.get("zone_centers") is not None:
        tool_state.zone_centers = np.array(plan["zone_centers"])
        tool_state.lon_scale = plan["lon_scale"]

    return tool_state


def compact_day(day: dict) -> dict:

    # Nur das, was der Agent festlegt (ohne nachgetragene POI-Daten)
    return {
        "day": day.get("day"),
        "title": day.get("title", ""),
        "blocks": {
            block: [
                {
                    "poi_id": stop.get("poi_id"),
                    "name": stop.get("name"),
                    "why": stop.get("why")
                }
                for stop in day.get("blocks", {}).get(block, [])
            ]
            for block in DAY_BLOCKS
        }
    }


def compact_itinerary(itinerary: dict) -> dict:
    return {
        "destination": itinerary.get("destination", ""),
        "summary": itinerary.get("summary", ""),
        "days": [compact_day(day) for day in itinerary.get("days", [])],
        "tips": itinerary.get("tips", [])
    }


def build_refinement_request(
        plan: dict,
        tool_state: ToolState,
        request: str,
        target_day: int | None = None
) -> str:

    known_pois = [
        {
            key: poi.get(key)
            for key in ("poi_id", "name", "category", "interest", "zone")
        }
        for poi in tool_state.pois
    ]

    if target_day is None:
        goal = (
            "Ziel: Überarbeite die bestehende Reiseroute gemäß dem "
            "Änderungswunsch. Behalte alles bei, was der Wunsch nicht "
            "betrifft. Verwende search_pois, wenn die bekannten POIs "
            "nicht zum Wunsch passen."
        )
    else:
        goal = (
            f"Ziel: Ändere NUR Tag {target_day}. Alle anderen Tage müssen "
            "EXAKT unverändert bleiben (gleiche Stopps, gleiche Reihenfolge, "
            "gleiche Texte). Vergleiche die JSON-Strukturen, um das "
            "sicherzustellen. Verwende für Tag "
            f"{target_day} keine POIs, die an anderen Tagen vorkommen, "
            f"und bevorzuge POIs mit zone {target_day}."
        )

    return (
        f"{build_user_request(plan['inputs'])}\n\n"
        f"{goal}\n\n"
        "Bestehende Reiseroute (JSON):\n"
        f"{json.dumps(compact_itinerary(plan['itinerary']), ensure_ascii=False)}\n\n"
        "Bekannte POIs (dürfen ohne neue Suche verwendet werden):\n"
        f"{json.dumps(known_pois, ensure_ascii=False)}\n\n"
        f"Änderungswunsch: {request}"
    )


def keep_only_target_day(
        answer: str,
        old_itinerary: dict,
        target_day: int
) -> tuple[str, list[int], list[dict]]:

    new_itinerary = normalize_itinerary(extract_json(answer))

    new_days = {day["day"]: day for day in new_itinerary["days"]}

    if target_day not in new_days:
        raise ValueError(
            f"Der Agent hat Tag {target_day} nicht zurückgegeben."
        )

    # Hat der Agent trotz Anweisung andere Tage verändert?
    changed_days = [
        day["day"]
        for day in old_itinerary["days"]
        if day["day"] != target_day
        and compact_day(day) != compact_day(new_days.get(day["day"], {}))
    ]

    # Orte der anderen Tage darf der neue Tag nicht noch einmal verwenden
    used_ids = set()
    used_names = set()

    for day in old_itinerary["days"]:
        if day["day"] != target_day:
            for block in DAY_BLOCKS:
                for stop in day["blocks"].get(block, []):
                    used_ids.add(str(stop["poi_id"]))
                    used_names.add(normalize_name(stop["name"]))

    duplicate_stops = []
    target = new_days[target_day]

    for block in DAY_BLOCKS:
        kept = []

        for stop in target.get("blocks", {}).get(block, []):
            if (
                str(stop.get("poi_id")) in used_ids
                or normalize_name(stop.get("name", "")) in used_names
            ):
                duplicate_stops.append(stop)
            else:
                kept.append(stop)

        target.setdefault("blocks", {})[block] = kept

    # Alte Reiseroute übernehmen und nur den Zieltag ersetzen
    merged = copy.deepcopy(old_itinerary)
    merged["days"] = [
        target if day["day"] == target_day else day
        for day in merged["days"]
    ]

    return json.dumps(merged, ensure_ascii=False), changed_days, duplicate_stops


def verify_other_days_unchanged(
        old_itinerary: dict,
        new_itinerary: dict,
        target_day: int
) -> None:

    old_days = {
        day["day"]: compact_day(day)
        for day in old_itinerary["days"]
        if day["day"] != target_day
    }
    new_days = {
        day["day"]: compact_day(day)
        for day in new_itinerary["days"]
        if day["day"] != target_day
    }

    if old_days != new_days:
        raise RuntimeError(
            "Die Prüfung hat Änderungen an anderen Tagen gefunden. "
            "Die Anpassung wurde verworfen."
        )


def merge_sources(old_sources: list[dict], new_sources: list[dict]) -> list[dict]:
    merged = {source["url"]: list(source["excerpts"]) for source in old_sources}

    for source in new_sources:
        excerpts = merged.setdefault(source["url"], [])
        for excerpt in source["excerpts"]:
            if excerpt not in excerpts:
                excerpts.append(excerpt)

    return [{"url": url, "excerpts": excerpts} for url, excerpts in merged.items()]


def refine_plan(
        plan: dict,
        request: str,
        settings: AgentSettings,
        target_day: int | None = None,
        on_progress: Callable[[str], None] | None = None
) -> dict:

    tool_state = tool_state_from_plan(plan)
    old_itinerary = plan["itinerary"]

    agent = TravelAgent(settings, on_progress=on_progress)
    result = agent.run(
        build_refinement_request(plan, tool_state, request, target_day),
        tool_state
    )

    if on_progress:
        on_progress("Änderungen werden geprüft …")

    answer = result.answer
    changed_days = []
    day_duplicates = []

    if target_day is not None:
        answer, changed_days, day_duplicates = keep_only_target_day(
            answer, old_itinerary, target_day
        )

    validation = validate_itinerary(
        answer,
        tool_state,
        relocate=target_day is None
    )

    if target_day is not None:
        verify_other_days_unchanged(
            old_itinerary, validation["itinerary"], target_day
        )

    ensure_stops_or_raise(validation["itinerary"], tool_state)

    # Vorherige Version aufheben, damit nichts verloren geht
    history = plan.get("history", []) + [{
        "itinerary": old_itinerary,
        "sources": plan["sources"],
        "saved_at": plan.get("updated_at", plan["created_at"])
    }]

    return {
        **plan,
        "updated_at": datetime.now().isoformat(timespec="minutes"),
        "itinerary": validation["itinerary"],
        "removed_stops": validation["removed_stops"],
        "duplicate_stops": validation["duplicate_stops"] + day_duplicates,
        "moved_stops": validation["moved_stops"],
        "sources": merge_sources(
            plan["sources"], collect_sources(tool_state.chunks)
        ),
        "trace": tool_state.trace,
        "timing": tool_state.timing,
        "poi_count": len(tool_state.pois),
        **zone_data_for_plan(tool_state),
        "history": history[-MAX_HISTORY:],
        "last_change": {
            "request": request,
            "target_day": target_day,
            "discarded_days": changed_days
        }
    }


def undo_last_change(plan: dict) -> dict:
    previous = plan["history"][-1]

    return {
        **plan,
        "updated_at": previous["saved_at"],
        "itinerary": previous["itinerary"],
        "sources": previous["sources"],
        "removed_stops": [],
        "duplicate_stops": [],
        "moved_stops": [],
        "history": plan["history"][:-1],
        "last_change": None
    }

"""Reiseroute des Agenten gegen die tatsächlich gefundenen POIs prüfen."""

from trip_planner.agent.response_parsing import extract_json, normalize_itinerary
from trip_planner.config import DAY_BLOCKS
from trip_planner.text_utils import normalize_name


def validate_itinerary(answer, tool_state, relocate=True):

    itinerary = normalize_itinerary(extract_json(answer))

    # Tatsächlich gefundene POIs als Referenz verwenden
    valid_pois = {
        str(poi["poi_id"]): poi
        for poi in tool_state.pois
        if poi.get("poi_id") is not None
    }

    removed_stops = []
    duplicate_stops = []

    # Orte, die der Agent in den falschen Tag gelegt hat:
    # (Ziel-Tag, Block, Stopp)
    moved_stops = []
    day_numbers = {day.get("day") for day in itinerary.get("days", [])}

    # Bereits eingeplante Orte (über ID und Name, da OSM einen Ort
    # manchmal doppelt führt, z. B. als Punkt und als Gebäude)
    used_ids = set()
    used_names = set()

    for day in itinerary.get("days", []):

        blocks = day.get("blocks", {})

        for block_name in DAY_BLOCKS:

            valid_stops = []

            for stop in blocks.get(block_name, []):

                poi_id = str(stop.get("poi_id", ""))

                if poi_id not in valid_pois:
                    removed_stops.append(stop)
                    continue

                # Echte POI-Daten übernehmen
                actual_poi = valid_pois[poi_id]
                name_key = normalize_name(actual_poi["name"])

                # Jeden Ort nur einmal in der Reiseroute verwenden
                if poi_id in used_ids or name_key in used_names:
                    duplicate_stops.append(stop)
                    continue

                used_ids.add(poi_id)
                used_names.add(name_key)

                stop["name"] = actual_poi["name"]
                stop["category"] = actual_poi["category"]
                stop["url"] = actual_poi["url"]
                stop["lat"] = actual_poi["lat"]
                stop["lon"] = actual_poi["lon"]

                # Ort liegt in der Zone eines anderen Tages:
                # in denselben Block des passenden Tages verschieben.
                # Beim Neuplanen eines einzelnen Tages abgeschaltet,
                # weil die anderen Tage unverändert bleiben müssen.
                zone = actual_poi.get("zone")

                if relocate and zone in day_numbers and zone != day.get("day"):
                    moved_stops.append((zone, block_name, stop))
                    continue

                valid_stops.append(stop)

            blocks[block_name] = valid_stops

        day["blocks"] = blocks

    for day in itinerary.get("days", []):
        for zone, block_name, stop in moved_stops:
            if day.get("day") == zone:
                day["blocks"][block_name].append(stop)

    return {
        "itinerary": itinerary,
        "removed_stops": removed_stops,
        "duplicate_stops": duplicate_stops,
        "moved_stops": [stop for _, _, stop in moved_stops],
        "valid_poi_count": len(valid_pois)
    }

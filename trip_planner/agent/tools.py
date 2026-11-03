"""Die Agenten-Tools mit den Python-Funktionen verbinden."""

from trip_planner.agent.tool_state import ToolState
from trip_planner.pois.search import search_pois
from trip_planner.rag.wikivoyage import retrieve_wikivoyage_context

# Python-Funktionen mit den Agent-Tools verbinden


def execute_tool(tool_name: str, arguments: dict, tool_state: ToolState):

    if tool_name == "search_pois":

        city = arguments.get("city", "")
        interests = arguments.get("interests", [])
        # Werte des Modells in den erlaubten Bereich bringen
        radius_m = min(max(int(arguments.get("radius_m") or 5000), 250), 20000)
        # Mindestanzahl je Modus (Fast Mode 40, sonst 30 pro Suche),
        # damit jedes Interesse genug Auswahl hat
        min_limit = tool_state.min_limit
        limit = min(max(int(arguments.get("limit") or min_limit), min_limit), 500)

        result = search_pois(
            city=city,
            interests=interests,
            radius_m=radius_m,
            limit=limit
        )

        if not result:
            result = {}

        new_pois = result.get("pois", [])

        # Jedem Ort seine Tageszone geben (Feld "zone")
        tool_state.assign_zones(new_pois)

        # Bereits vorhandene POIs nicht doppelt speichern
        existing_ids = {
            str(poi.get("poi_id"))
            for poi in tool_state.pois
        }

        for poi in new_pois:
            poi_id = str(poi.get("poi_id"))

            if poi_id not in existing_ids:
                tool_state.pois.append(poi)
                existing_ids.add(poi_id)

        # Stadtinformationen speichern
        tool_state.city_metadata.update({
            "city": result.get("city", city),
            "latitude": result.get("latitude"),
            "longitude": result.get("longitude")
        })

        return result

    elif tool_name == "retrieve_guides":

        destination = arguments.get("destination", "")
        query = arguments.get("query") or destination
        top_k = min(max(int(arguments.get("top_k") or 5), 1), 10)

        results = retrieve_wikivoyage_context(
            destination=destination,
            query=query,
            top_k=top_k
        )

        existing_chunk_ids = {
            chunk["chunk_id"]
            for chunk in tool_state.chunks
        }

        for chunk in results:
            if chunk["chunk_id"] not in existing_chunk_ids:
                tool_state.chunks.append(chunk)
                existing_chunk_ids.add(chunk["chunk_id"])

        return results

    else:
        raise ValueError(f"Unbekanntes Tool: {tool_name}")

# Tool-Aufrufe lesbar beschreiben (Fortschritt und Trace)


def describe_tool_call(tool_name, arguments):
    if tool_name == "search_pois":
        return (
            f"Suche Orte in {arguments.get('city')} "
            f"({', '.join(arguments.get('interests', []))}, "
            f"Radius {arguments.get('radius_m')} m)"
        )

    if tool_name == "retrieve_guides":
        return f"Durchsuche Wikivoyage: „{arguments.get('query')}“"

    return f"Rufe {tool_name} auf"

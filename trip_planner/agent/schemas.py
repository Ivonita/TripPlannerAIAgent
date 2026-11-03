"""Tool-Definitionen und JSON-Schema der Reiseroute (Structured Output)."""

from trip_planner.config import DAY_BLOCKS
from trip_planner.pois.tags import INTEREST_TAGS

AGENT_TOOLS = [
    {
        "type": "function",
        "name": "search_pois",
        "description": (
            "Sucht interessante Orte in einer Stadt über OpenStreetMap. "
            "Verwende dieses Tool, um konkrete Orte für die Reiseroute zu finden."
        ),
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "Name der Stadt, zum Beispiel Berlin."
                },
                "interests": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "enum": list(INTEREST_TAGS)
                    },
                    "description": "Interessen des Nutzers. Nur diese Werte sind erlaubt."
                },
                "radius_m": {
                    "type": "integer",
                    "description": "Suchradius in Metern."
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximale Anzahl der POIs, mindestens 40."
                }
            },
            "required": ["city", "interests", "radius_m", "limit"],
            "additionalProperties": False
        }
    },
    {
        "type": "function",
        "name": "retrieve_guides",
        "description": (
            "Sucht relevante Reiseinformationen aus Wikivoyage. "
            "Verwende dieses Tool für Hintergrundwissen, Reisetipps "
            "und Informationen über das Reiseziel."
        ),
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {
                "destination": {
                    "type": "string",
                    "description": "Reiseziel, z. B. Berlin."
                },
                "query": {
                    "type": "string",
                    "description": "Gesuchte Reiseinformationen."
                },
                "top_k": {
                    "type": "integer",
                    "description": "Anzahl der relevanten Textabschnitte."
                }
            },
            "required": ["destination", "query", "top_k"],
            "additionalProperties": False
        }
    }
]

STOP_SCHEMA = {
    "type": "object",
    "properties": {
        "poi_id": {
            "type": "string",
            "description": "ID aus den search_pois-Ergebnissen."
        },
        "name": {
            "type": "string",
            "description": "Name des POI."
        },
        "why": {
            "type": "string",
            "description": "Warum dieser Ort zu den Wünschen des Nutzers passt."
        }
    },
    "required": ["poi_id", "name", "why"],
    "additionalProperties": False
}

ITINERARY_FORMAT = {
    "type": "json_schema",
    "name": "itinerary",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "destination": {"type": "string"},
            "summary": {"type": "string"},
            "days": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "day": {"type": "integer"},
                        "title": {"type": "string"},
                        "blocks": {
                            "type": "object",
                            "properties": {
                                block: {"type": "array", "items": STOP_SCHEMA}
                                for block in DAY_BLOCKS
                            },
                            "required": list(DAY_BLOCKS),
                            "additionalProperties": False
                        }
                    },
                    "required": ["day", "title", "blocks"],
                    "additionalProperties": False
                }
            },
            "tips": {
                "type": "array",
                "items": {"type": "string"}
            }
        },
        "required": ["destination", "summary", "days", "tips"],
        "additionalProperties": False
    }
}

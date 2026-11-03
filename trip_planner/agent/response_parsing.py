"""Antwort des Modells prüfen und in eine saubere Reiseroute umwandeln."""

import json
import re

from trip_planner.config import DAY_BLOCKS
from trip_planner.errors import ItineraryParseError


def check_final_response(response):

    raw_output = getattr(response, "output_text", "") or ""

    # Antwort abgeschnitten, z. B. weil das Token-Limit erreicht wurde
    if getattr(response, "status", None) == "incomplete":
        details = getattr(response, "incomplete_details", None)
        reason = getattr(details, "reason", None) or "unbekannt"

        raise ItineraryParseError(
            f"Die Antwort des Modells ist unvollständig (Grund: {reason}). "
            "Versuche es mit weniger Tagen oder einem ruhigeren Tempo.",
            raw_output
        )

    # Das Modell hat die Anfrage abgelehnt
    for item in getattr(response, "output", None) or []:
        for part in getattr(item, "content", None) or []:
            if getattr(part, "type", None) == "refusal":
                raise ItineraryParseError(
                    f"Das Modell hat die Anfrage abgelehnt: {part.refusal}",
                    raw_output
                )

    if not raw_output.strip():
        raise ItineraryParseError(
            "Das Modell hat keine Reiseroute geliefert. "
            "Bitte versuche es noch einmal.",
            raw_output
        )


def extract_json(raw_output):

    # Kommt trotz Structured Output Text um das JSON herum
    # (z. B. ```json … ```), wird das JSON herausgeschnitten.
    text = (raw_output or "").strip()

    if not text:
        raise ItineraryParseError("Die Antwort des Modells ist leer.", raw_output)

    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)

    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")

        try:
            data = json.loads(text[start:end + 1]) if start != -1 and end > start else None
        except json.JSONDecodeError as error:
            raise ItineraryParseError(
                "Die Antwort des Modells ist kein gültiges JSON "
                f"(Zeile {error.lineno}, Spalte {error.colno}: {error.msg}).",
                raw_output
            ) from error

        if data is None:
            raise ItineraryParseError(
                "In der Antwort des Modells wurde kein JSON gefunden.",
                raw_output
            )

    if not isinstance(data, dict) or not isinstance(data.get("days"), list):
        raise ItineraryParseError(
            "Die Antwort des Modells hat nicht die erwartete Struktur "
            "(es fehlt die Liste „days“).",
            raw_output
        )

    return data

# Antwort in eine saubere Struktur bringen


def normalize_itinerary(itinerary):

    # Fehlende oder falsch typisierte Felder reparieren, damit die
    # Anzeige später nicht an einer kaputten Antwort abstürzt
    days = []

    for day in itinerary.get("days", []):
        if not isinstance(day, dict):
            continue

        blocks = day.get("blocks")
        blocks = blocks if isinstance(blocks, dict) else {}

        # Tagesnummer als Zahl; fehlt sie, fortlaufend nummerieren
        number = day.get("day")

        if isinstance(number, str) and number.strip().isdigit():
            number = int(number)

        if not isinstance(number, int) or isinstance(number, bool):
            number = len(days) + 1

        days.append({
            "day": number,
            "title": str(day.get("title") or ""),
            # Stopps ohne poi_id sind unbrauchbar; alle anderen Felder
            # (auch nachgetragene wie lat/lon) bleiben erhalten
            "blocks": {
                block: [
                    {
                        **stop,
                        "poi_id": str(stop["poi_id"]),
                        "name": str(stop.get("name") or "Unbekannter Ort"),
                        "why": str(stop.get("why") or "")
                    }
                    for stop in blocks.get(block)
                    if isinstance(stop, dict) and stop.get("poi_id")
                ]
                if isinstance(blocks.get(block), list) else []
                for block in DAY_BLOCKS
            }
        })

    tips = itinerary.get("tips")

    return {
        "destination": str(itinerary.get("destination") or ""),
        "summary": str(itinerary.get("summary") or ""),
        "days": days,
        "tips": [str(tip) for tip in tips] if isinstance(tips, list) else []
    }

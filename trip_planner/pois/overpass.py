"""POI-Abfrage über die Overpass API (OpenStreetMap)."""

import math

import streamlit as st

from trip_planner.config import OVERPASS_TIMEOUT_S, OVERPASS_URL
from trip_planner.errors import ServiceError
from trip_planner.http_client import api_request, parse_json_response
from trip_planner.pois.tags import INTEREST_TAGS, is_food_chain

# Overpass-Abfrage erstellen und POIs abrufen


def build_overpass_query(lat, lon, radius_m, interests):

    filters = []

    for interest in interests:
        # Eine Prüffunktion (drittes Element) wird erst in fetch_pois angewendet
        for key, value, *_ in INTEREST_TAGS[interest]:

            if value == "*":
                tag_filter = f'["{key}"]'
            else:
                tag_filter = f'["{key}"="{value}"]'

            for element_type in ("node", "way", "relation"):
                filters.append(
                    f"{element_type}(around:{radius_m}, {lat}, {lon})"
                    f"{tag_filter};"
                )

    filters = list(dict.fromkeys(filters))

    return (
        f"[out:json][timeout:{OVERPASS_TIMEOUT_S - 5}];("
        + "".join(filters)
        +");out center tags;"
    )

# POI-Anfrage mit 30 Minuten Cache


@st.cache_data(ttl=1800, show_spinner=False)
def fetch_pois(lat, lon, radius_m, interests):

    query = build_overpass_query(
        lat, lon, radius_m, interests
    )

    response = api_request(
        "POST",
        OVERPASS_URL,
        data={"data": query},
        timeout=OVERPASS_TIMEOUT_S,
        # 2 statt 3 Versuche: 2 × 60 s passen noch ins Zeitlimit des Agenten
        attempts=2,
        service="Overpass (POI-Suche)"
    )

    data = parse_json_response(response, "Overpass (POI-Suche)")

    if not isinstance(data, dict):
        raise ServiceError("Overpass hat eine unerwartete Antwort geliefert.")

    # Overpass meldet abgebrochene Abfragen mit HTTP 200 und einem "remark"
    remark = data.get("remark", "")

    if "runtime error" in remark.lower():
        raise ServiceError(
            "Die POI-Suche wurde von Overpass abgebrochen, vermutlich weil "
            "der Suchbereich zu groß ist. Versuche einen kleineren Radius."
        )

    elements = data.get("elements", [])

    if not isinstance(elements, list):
        elements = []

    pois = []
    seen_ids = set()

    for element in elements:

        # Unvollständige oder kaputte Einträge überspringen
        if not isinstance(element, dict):
            continue

        tags = element.get("tags")
        center = element.get("center")
        tags = tags if isinstance(tags, dict) else {}
        center = center if isinstance(center, dict) else {}

        try:
            poi_lat = float(element.get("lat", center.get("lat")))
            poi_lon = float(element.get("lon", center.get("lon")))
        except (TypeError, ValueError):
            continue

        osm_type = element.get("type", "node")
        osm_id = element.get("id")
        poi_id = f"{osm_type}/{osm_id}"

        if poi_id in seen_ids:
            continue

        seen_ids.add(poi_id)

        # Orte ohne Namen kann man in der Reiseroute nicht sinnvoll empfehlen
        name = tags.get("name")

        if not isinstance(name, str) or not name.strip():
            continue

        # Nur lokale Cafés und Restaurants, keine Ketten
        if is_food_chain(tags):
            continue

        category = "point_of_interest"
        matched_interest = None

        for interest in interests:
            for key, value, *check in INTEREST_TAGS[interest]:
                if key in tags and (
                    value == "*" or tags[key] == value
                ) and (not check or check[0](tags)):

                    category = tags[key]
                    matched_interest = interest
                    break
            if category != "point_of_interest":
                break

        # Kein Interesse passt, z. B. ein Museum, das kein Kunstmuseum ist
        if matched_interest is None:
            continue

        url = (
            tags.get("website")
            or tags.get("contact:website")
            or f"https://openstreetmap.org/{osm_type}/{osm_id}"
        )

        # Grundbewertung: je näher am Zentrum, desto höher (1 bis 0)
        distance_m = math.hypot(
            (poi_lat - lat) * 111_320,
            (poi_lon - lon) * 111_320 * math.cos(math.radians(lat))
        )

        pois.append({
            "poi_id": poi_id,
            "name": name.strip(),
            "category": category,
            "interest": matched_interest,
            "lat": poi_lat,
            "lon": poi_lon,
            "url": url,
            "_base_score": round(max(0.0, 1 - distance_m / radius_m), 3),
        })

    # Alle Kandidaten zurückgeben: Feedback-Boosts und Auswahl
    # passieren in search_pois, damit neues Feedback sofort wirkt
    return pois

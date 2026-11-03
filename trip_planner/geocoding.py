"""Reiseziele mit Nominatim in Koordinaten umwandeln."""

import streamlit as st

from trip_planner.config import NOMINATIM_URL
from trip_planner.errors import LocationNotFoundError, ServiceError
from trip_planner.http_client import api_request, parse_json_response

# Stadt mit Nominatim geocodieren


@st.cache_data(ttl=86400, show_spinner=False)
def geocode_city(city:str) -> dict:
    city = city.strip()

    if not city:
        raise ValueError("Bitte gib ein Reiseziel ein.")

    response = api_request(
        "GET",
        NOMINATIM_URL,
        params={
            "q": city,
            "format": "jsonv2",
            "limit": 1,
        },
        timeout=20,
        service="Nominatim (Geocoding)"
    )

    results = parse_json_response(response, "Nominatim (Geocoding)")

    if not isinstance(results, list) or not results:
        raise LocationNotFoundError(
            f"Das Reiseziel „{city}“ wurde nicht gefunden. Prüfe die "
            "Schreibweise oder ergänze das Land, z. B. „Paris, Frankreich“."
        )

    result = results[0]

    try:
        return {
            "display_name": result.get("display_name") or city,
            "lat": float(result["lat"]),
            "lon": float(result["lon"]),
        }
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise ServiceError(
            f"Nominatim hat für „{city}“ keine gültigen Koordinaten geliefert."
        ) from error

"""Zentrale POI-Suche: Overpass-Ergebnisse filtern, mit Feedback ranken, ausgewogen auswählen."""

from trip_planner.errors import LocationNotFoundError, ServiceError
from trip_planner.feedback import feedback_store
from trip_planner.geocoding import geocode_city
from trip_planner.pois.overpass import fetch_pois
from trip_planner.pois.tags import INTEREST_TAGS
from trip_planner.text_utils import make_city_key


def balance_by_interest(pois, interests, limit):

    # Overpass liefert die Orte nach ID sortiert, nicht nach Interesse.
    # Einfach die ersten `limit` zu nehmen, ergibt fast nur Restaurants,
    # weil es davon viel mehr gibt. Deshalb abwechselnd je Interesse wählen.
    groups = {interest: [] for interest in interests}

    for poi in pois:
        groups.setdefault(poi["interest"], []).append(poi)

    balanced = []
    queues = [group for group in groups.values() if group]

    while queues and len(balanced) < limit:
        for queue in queues:
            if queue and len(balanced) < limit:
                balanced.append(queue.pop(0))

        queues = [queue for queue in queues if queue]

    return balanced

# Die zentrale Funktion search_pois()


def search_pois(
        city: str,
        interests: list[str] | str,
        radius_m: int = 5000,
        limit: int = 100,
) -> dict:

    if isinstance(interests, str):
        interests = [interests]

    interests = sorted({
        interest.strip().lower()
        for interest in interests
        if isinstance(interest, str) and interest.strip()
    })

    if not interests:
        raise ValueError("Bitte gib mindestens ein Interesse an.")

    unknown = set(interests) - set(INTEREST_TAGS)

    if unknown:
        raise ValueError(
            f"Unbekannte Interessen: {', '.join(sorted(unknown))}. "
            f"Erlaubt sind: {', '.join(INTEREST_TAGS)}."
        )

    if not 250 <= radius_m <= 20000:
        raise ValueError("Der Radius muss zwischen 250 und 20000 m liegen.")

    if not 1 <= limit <= 500:
        raise ValueError("Das Limit muss zwischen 1 und 500 liegen.")

    try:
        location = geocode_city(city)

        pois = fetch_pois(
            location["lat"],
            location["lon"],
            radius_m,
            tuple(interests),
        )

        # Nutzer-Feedback für diese Stadt in die Bewertung einrechnen
        boost = feedback_store.boost_map(make_city_key(location["display_name"]))

        for poi in pois:
            poi["_score"] = round(
                poi["_base_score"] + boost.get(poi["poi_id"], 0.0), 3
            )

        pois.sort(key=lambda poi: poi["_score"], reverse=True)

        # Je Interesse die am besten bewerteten Orte auswählen
        pois = balance_by_interest(pois, interests, limit)

    # Diese Fehler haben schon eine verständliche Meldung
    except (ServiceError, LocationNotFoundError):
        raise

    except Exception as exc:
        raise ServiceError(
            f"Die POI-Suche für „{city}“ ist fehlgeschlagen: {exc}"
        ) from exc

    result = {
        "city": location["display_name"],
        "center": {
            "lat": location["lat"],
            "lon": location["lon"],
        },
        "count": len(pois),
        "pois": pois,
    }

    # Hinweis für den Agenten, wie er weitermachen kann
    if not pois:
        result["hint"] = (
            "Keine passenden Orte gefunden. Versuche einen größeren "
            "radius_m (bis 20000) oder andere Interessen."
        )

    return result

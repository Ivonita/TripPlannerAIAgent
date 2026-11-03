"""Welche OpenStreetMap-Tags zu welchem Interesse gehören, plus Filter."""

import re

from trip_planner.text_utils import normalize_name

# Kunstmuseen erkennen

ART_MUSEUM_NAME = re.compile(
    r"galerie|gallery|kunst|pinakothek|\bart\b",
    re.IGNORECASE
)

# Kunstmuseen, die weder getaggt sind noch nach Kunst klingen
KNOWN_ART_MUSEUMS = {
    "bode-museum",
}


def is_art_museum(tags):

    # Eindeutig als Kunstmuseum getaggt oder bekannt
    if (
        tags.get("museum") == "art"
        or tags.get("name", "").strip().lower() in KNOWN_ART_MUSEUMS
    ):
        return True

    # Viele Museen haben keinen museum-Tag (z. B. James-Simon-Galerie):
    # dann entscheidet der Name
    if "museum" not in tags:
        return bool(ART_MUSEUM_NAME.search(tags.get("name", "")))

    return False

# Interessen auf OpenStreetMap-Tags abbilden


INTEREST_TAGS = {
    "outdoors": [
        ("leisure", "park"),
        ("leisure", "nature_reserve"),
        ("natural", "beach"),
        ("route", "hiking"),
        ("sport", "climbing"),
    ],
    "food": [
        ("amenity", "restaurant"),
        ("amenity", "cafe"),
        ("amenity", "fast_food"),
    ],
    "family": [
        ("leisure", "playground"),
        ("tourism", "zoo"),
        ("tourism", "aquarium"),
    ],
    "art": [
        ("tourism", "gallery"),
        ("amenity", "arts_centre"),
        # Optionales drittes Element: Prüffunktion, die die Tags
        # zusätzlich erfüllen müssen
        ("tourism", "museum", is_art_museum),
    ],
    "shopping": [
        ("shop", "mall"),
        ("shop", "department_store")
    ]
}

# Gastronomie-Ketten herausfiltern

FOOD_AMENITIES = {"cafe", "restaurant", "fast_food"}

# Fallback, falls ein Kettenstandort in OSM keine brand-Tags hat
CHAIN_NAMES = {
    "starbucks", "mcdonalds", "burger king", "kfc", "subway",
    "dunkin", "costa coffee", "tim hortons", "pizza hut", "dominos",
    "papa johns", "five guys", "taco bell", "wendys", "popeyes",
    "nordsee", "vapiano", "hard rock cafe", "pret a manger",
    "coffee fellows", "dean & david", "ben & jerrys"
}


def is_food_chain(tags):

    if tags.get("amenity") not in FOOD_AMENITIES:
        return False

    # Ketten sind in OSM über brand-Tags gekennzeichnet
    if any(key in tags for key in ("brand", "brand:wikidata", "brand:wikipedia")):
        return True

    name = normalize_name(tags.get("name", ""))

    return any(chain in name for chain in CHAIN_NAMES)

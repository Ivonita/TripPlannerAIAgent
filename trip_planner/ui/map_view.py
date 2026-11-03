"""Interaktive Karte der Reiseroute (PyDeck)."""

import math

import pydeck as pdk
import streamlit as st

from trip_planner.config import DAY_BLOCKS

# Reiseroute auf einer Karte anzeigen

DAY_COLORS = [
    [230, 85, 13],
    [49, 130, 189],
    [49, 163, 84],
    [117, 107, 177],
    [214, 39, 40],
    [140, 86, 75],
    [23, 190, 207],
]


def build_map_points(days):

    # Stopps in zeitlicher Reihenfolge: Tag → Block → Position
    points = []

    for day in days:
        order = 0

        for block, label in DAY_BLOCKS.items():
            for stop in day["blocks"].get(block, []):

                # Ältere gespeicherte Reiserouten haben keine Koordinaten
                if stop.get("lat") is None or stop.get("lon") is None:
                    continue

                order += 1
                points.append({
                    "lat": stop["lat"],
                    "lon": stop["lon"],
                    "name": stop["name"],
                    "category": stop.get("category", "").replace("_", " "),
                    "day": day["day"],
                    "block": label,
                    "order": str(order),
                    "color": DAY_COLORS[(day["day"] - 1) % len(DAY_COLORS)]
                })

    return points


def build_map_paths(points):

    # Eine Linie pro Tag, die die Stopps nacheinander verbindet
    paths = {}

    for point in points:
        path = paths.setdefault(point["day"], {
            "day": point["day"],
            "color": point["color"],
            "path": []
        })
        path["path"].append([point["lon"], point["lat"]])

    return [path for path in paths.values() if len(path["path"]) > 1]


def calculate_view_state(points):
    lats = [point["lat"] for point in points]
    lons = [point["lon"] for point in points]

    center_lat = (min(lats) + max(lats)) / 2
    center_lon = (min(lons) + max(lons)) / 2

    # Ausdehnung in Grad; Längengrade werden zum Pol hin schmaler
    lat_span = max(lats) - min(lats)
    lon_span = (max(lons) - min(lons)) * math.cos(math.radians(center_lat))
    span = max(lat_span, lon_span)

    if span == 0:
        zoom = 14
    else:
        # Zoom 0 zeigt ca. 360°, jede Stufe halbiert den Ausschnitt
        zoom = math.log2(360 / span) - 1.5

    return pdk.ViewState(
        latitude=center_lat,
        longitude=center_lon,
        zoom=max(3, min(zoom, 15)),
        pitch=0,
        # Weicher Übergang, z. B. beim Wechsel des Tagesfilters
        transition_duration=600
    )


# Sanftes Zoomen mit Mausrad/Trackpad, kein versehentliches Drehen
MAP_VIEW = pdk.View(
    "MapView",
    controller={
        "scrollZoom": {"smooth": True, "speed": 0.05},
        "inertia": 300,
        "doubleClickZoom": True,
        "dragRotate": False,
        "touchRotate": False
    }
)


def render_map(days):
    all_points = build_map_points(days)

    if not all_points:
        st.info(
            "Für diese Reiseroute sind keine Koordinaten gespeichert. "
            "Erstelle sie neu, um die Karte zu sehen."
        )
        return

    day_options = [0] + [day["day"] for day in days]

    # Nach einer neuen Reiseroute kann der alte Tag ungültig sein
    if st.session_state.get("map_day_filter") not in day_options:
        st.session_state["map_day_filter"] = 0

    if "map_style" not in st.session_state:
        st.session_state["map_style"] = (
            "Dunkel" if st.context.theme.type == "dark" else "Hell"
        )

    col1, col2 = st.columns([3, 1])

    with col1:
        selected_day = st.selectbox(
            "Tag anzeigen",
            options=day_options,
            format_func=lambda day: "Gesamte Reise" if day == 0 else f"Tag {day}",
            key="map_day_filter",
            help="Zeigt nur die Stopps und die Route eines Tages."
        )

    with col2:
        map_style = st.radio(
            "Kartenstil",
            options=["Hell", "Dunkel"],
            horizontal=True,
            key="map_style",
            help="Hell zeigt Straßen und Grünflächen am deutlichsten."
        )

    points = [
        point for point in all_points
        if selected_day == 0 or point["day"] == selected_day
    ]

    if not points:
        st.info("Für diesen Tag gibt es keine Stopps mit Koordinaten.")
        return

    dark = map_style == "Dunkel"

    layers = [
        pdk.Layer(
            "PathLayer",
            data=build_map_paths(points),
            get_path="path",
            get_color="color",
            # Breite in Metern, auf 3–5 px begrenzt. Kein width_units:
            # pydeck würde den String "pixels" als Ausdruck auswerten.
            get_width=20,
            width_min_pixels=3,
            width_max_pixels=5,
            opacity=0.8
        ),
        pdk.Layer(
            "ScatterplotLayer",
            data=points,
            get_position="[lon, lat]",
            get_fill_color="color",
            get_line_color=[255, 255, 255] if dark else [40, 40, 40],
            stroked=True,
            line_width_min_pixels=1.5,
            # Radius in Metern: wächst beim Hineinzoomen mit,
            # bleibt aber zwischen 5 und 12 px gut sicht- und klickbar
            get_radius=40,
            radius_min_pixels=5,
            radius_max_pixels=12,
            pickable=True,
            auto_highlight=True,
            highlight_color=[255, 255, 255, 120]
        ),
        pdk.Layer(
            "TextLayer",
            data=points,
            get_position="[lon, lat]",
            get_text="order",
            get_color=[255, 255, 255] if dark else [20, 20, 20],
            get_size=14,
            get_pixel_offset=[0, -18]
        )
    ]

    st.pydeck_chart(
        pdk.Deck(
            layers=layers,
            views=[MAP_VIEW],
            initial_view_state=calculate_view_state(points),
            # ROAD (CARTO Voyager) zeigt Straßen deutlicher als LIGHT
            map_style=pdk.map_styles.DARK if dark else pdk.map_styles.ROAD,
            tooltip={
                "html": (
                    "<b>{name}</b><br/>"
                    "{category}<br/>"
                    "Tag {day} · {block} · Stopp {order}"
                ),
                "style": {"fontSize": "13px", "padding": "6px 8px"}
            }
        ),
        height=450,
        # Fester Schlüssel: Die Karte wird bei anderen Klicks
        # (z. B. Feedback) nicht neu aufgebaut
        key="trip_map"
    )

    st.caption(
        "Die Zahlen zeigen die Reihenfolge der Stopps pro Tag. "
        "Jeder Tag hat seine eigene Farbe. Mausrad oder Trackpad zoomen, "
        "Ziehen verschiebt die Karte, Doppelklick zoomt hinein."
    )

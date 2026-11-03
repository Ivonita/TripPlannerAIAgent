"""Seitenleiste mit den Einstellungen für den Agenten."""

import streamlit as st

from trip_planner.config import FAST_MODE_MAX_STEPS, MODEL_OPTIONS
from trip_planner.ui.session import save_settings

# Seitenleiste mit Einstellungen


def render_sidebar():
    with st.sidebar:
        st.header("⚙️ Einstellungen")

        st.toggle(
            "⚡ Fast Mode",
            key="setting_fast_mode",
            on_change=save_settings,
            help=(
                "Eine breite POI-Suche und höchstens eine Wikivoyage-Suche, "
                f"maximal {FAST_MODE_MAX_STEPS} Schritte. Deutlich schneller "
                "und günstiger, dafür etwas weniger Auswahl."
            )
        )

        st.selectbox(
            "Modell",
            options=list(dict.fromkeys(
                MODEL_OPTIONS + [st.session_state["setting_model"]]
            )),
            key="setting_model",
            accept_new_options=True,
            on_change=save_settings,
            help="OpenAI-Modell für den Agenten. Du kannst auch einen anderen Modellnamen eintippen."
        )

        st.slider(
            "Max. Agenten-Schritte",
            min_value=2,
            max_value=15,
            key="setting_max_steps",
            on_change=save_settings,
            disabled=st.session_state["setting_fast_mode"],
            help=(
                "Wie oft der Agent höchstens Tools aufrufen darf. Mehr "
                "Schritte = gründlicher, aber langsamer. Im Fast Mode fest "
                f"auf {FAST_MODE_MAX_STEPS}."
            )
        )

        st.slider(
            "Zeitlimit (Sekunden)",
            min_value=60,
            max_value=300,
            step=30,
            key="setting_timeout_s",
            on_change=save_settings,
            help="Danach bricht der Agent ab, damit die App nicht hängen bleibt."
        )

        st.divider()

        if st.button(
            "🧹 Cache leeren",
            help=(
                "Geocoding (24 h), POI-Suchen (30 min) und Wikivoyage-Indizes "
                "(24 h) werden zwischengespeichert. Leeren, wenn du frische "
                "Daten möchtest."
            )
        ):
            st.cache_data.clear()
            st.toast("Cache geleert")

        st.caption(
            "Einstellungen werden automatisch gespeichert und gelten "
            "für neue Reiserouten und Anpassungen."
        )

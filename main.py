"""Einstiegspunkt der Streamlit-App: `streamlit run main.py`."""

import streamlit as st

# .env.local wird beim Import in trip_planner/config.py geladen
from trip_planner.ui.app import run

# Muss der erste Streamlit-Befehl sein
st.set_page_config(
    page_title="AI Travelplanner",
    page_icon="🧭",
    layout="wide"
)

run()

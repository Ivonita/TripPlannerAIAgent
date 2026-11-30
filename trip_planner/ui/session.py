"""Streamlit-Session-State: Eingaben, Einstellungen und Reiseroute laden und speichern."""

import streamlit as st

from trip_planner.agent.travel_agent import AgentSettings
from trip_planner.config import (
    DEFAULT_INPUTS,
    DEFAULT_SETTINGS,
    MAX_DAYS,
    PACE_OPTIONS,
)
from trip_planner.planning.plans import repair_plan
from trip_planner.pois.tags import INTEREST_TAGS
from trip_planner.storage import app_state_store


def current_settings() -> dict:
    return {
        key: st.session_state[f"setting_{key}"]
        for key in DEFAULT_SETTINGS
    }


def agent_settings() -> AgentSettings:

    # Einstellungen aus der Seitenleiste für den Agenten
    return AgentSettings(**current_settings())


def persist_state(inputs: dict | None = None) -> None:

    # Eingaben, Reiseroute und Einstellungen gemeinsam speichern
    app_state_store.save({
        "inputs": inputs if inputs is not None else current_inputs(),
        "plan": st.session_state.get("plan"),
        "settings": current_settings()
    })


def save_settings() -> None:

    # Callback der Seitenleiste: Einstellungen sofort speichern
    persist_state()


def load_settings(saved: dict) -> None:
    settings = saved.get("settings")
    settings = {**DEFAULT_SETTINGS, **(settings if isinstance(settings, dict) else {})}

    # Ungültige gespeicherte Werte durch Standardwerte ersetzen
    if not isinstance(settings["model"], str) or not settings["model"].strip():
        settings["model"] = DEFAULT_SETTINGS["model"]

    if not isinstance(settings["fast_mode"], bool):
        settings["fast_mode"] = DEFAULT_SETTINGS["fast_mode"]

    if not isinstance(settings["max_steps"], int) or not 2 <= settings["max_steps"] <= 15:
        settings["max_steps"] = DEFAULT_SETTINGS["max_steps"]

    if not isinstance(settings["timeout_s"], int) or not 60 <= settings["timeout_s"] <= 300:
        settings["timeout_s"] = DEFAULT_SETTINGS["timeout_s"]

    for key, value in settings.items():
        st.session_state[f"setting_{key}"] = value


def apply_inputs(saved_inputs) -> None:

    # Gespeicherte Eingaben ins Formular übernehmen. Muss vor dem
    # Rendern des Formulars laufen (beim Start oder in einem Callback)
    inputs = {
        **DEFAULT_INPUTS,
        **(saved_inputs if isinstance(saved_inputs, dict) else {})
    }

    # Gespeicherte Werte nur übernehmen, wenn sie noch gültig sind,
    # sonst stürzen die Eingabefelder beim Start ab
    if not isinstance(inputs["destination"], str):
        inputs["destination"] = DEFAULT_INPUTS["destination"]

    if not isinstance(inputs["days"], int) or not 1 <= inputs["days"] <= MAX_DAYS:
        inputs["days"] = DEFAULT_INPUTS["days"]

    if not isinstance(inputs["interests"], list):
        inputs["interests"] = DEFAULT_INPUTS["interests"]

    inputs["interests"] = [
        interest for interest in inputs["interests"]
        if interest in INTEREST_TAGS
    ]

    if inputs["pace"] not in PACE_OPTIONS:
        inputs["pace"] = DEFAULT_INPUTS["pace"]

    if not isinstance(inputs["constraints"], str):
        inputs["constraints"] = ""

    for key, value in inputs.items():
        st.session_state[f"input_{key}"] = value


def init_session_state() -> None:

    # Nur beim ersten Lauf einer Sitzung (z. B. nach einem Reload)
    if "app_state_loaded" in st.session_state:
        return

    saved = app_state_store.load()

    apply_inputs(saved.get("inputs"))
    load_settings(saved)

    st.session_state["plan"] = repair_plan(saved.get("plan"))

    if saved.get("plan") and not st.session_state["plan"]:
        st.session_state["state_warning"] = (
            "Die gespeicherte Reiseroute war beschädigt und wurde "
            "verworfen. Bitte erstelle sie neu."
        )

    st.session_state["app_state_loaded"] = True


def current_inputs() -> dict:
    return {
        key: st.session_state[f"input_{key}"]
        for key in DEFAULT_INPUTS
    }

"""Hauptseite der App: Anleitung, Formular und Ablauf beim Erstellen einer Route."""

import streamlit as st

from trip_planner.config import (
    INTEREST_LABELS,
    MAX_CONSTRAINTS_LENGTH,
    MAX_DAYS,
    PACE_OPTIONS,
)
from trip_planner.geocoding import geocode_city
from trip_planner.planning.inputs import clean_inputs, validate_inputs
from trip_planner.planning.plans import generate_plan
from trip_planner.pois.tags import INTEREST_TAGS
from trip_planner.ui.history_view import record_search, render_history
from trip_planner.ui.plan_view import render_plan, show_error
from trip_planner.ui.session import (
    agent_settings,
    current_inputs,
    init_session_state,
    persist_state,
)
from trip_planner.ui.sidebar import render_sidebar


def run() -> None:
    init_session_state()
    render_sidebar()

    st.title("🧭 AI Travelplanner")
    st.caption(
        "Dein persönlicher AI-Reiseplaner für maßgeschneiderte Routen und einzigartige Erlebnisse."
        # "Personalisierte Reiserouten aus OpenStreetMap-Orten "
        # "und Wikivoyage-Wissen"
    )

    render_instructions()
    submitted = render_trip_form()

    if st.session_state.get("state_warning"):
        st.warning(st.session_state.pop("state_warning"))

    if submitted:
        handle_submit()

    render_current_plan()

    # Verlauf erst am Ende: so erscheint eine gerade erstellte Route
    # schon in der Liste. Streamlit hängt ihn unten an die Seitenleiste
    with st.sidebar:
        st.divider()
        render_history()


def render_instructions() -> None:
    with st.expander("ℹ️ So funktioniert's", expanded=not st.session_state["plan"]):
        st.markdown(
            "1. **Reiseziel, Dauer, Tempo und Interessen** wählen. Unter "
            "„Einschränkungen“ kannst du Wünsche angeben, z. B. „barrierefrei“.\n"
            "2. **Generate Itinerary** klicken. Der Agent sucht passende Orte in "
            "OpenStreetMap, liest Reisetipps auf Wikivoyage und plant die Tage "
            "so, dass die Orte eines Tages nah beieinanderliegen.\n"
            "3. Die Route mit **✏️ Reiseroute anpassen** verfeinern, z. B. "
            "„mehr Outdoor“ oder nur einen Tag neu planen.\n"
            "4. Orte mit **👍/👎** bewerten. Das verbessert künftige Vorschläge "
            "für diese Stadt.\n\n"
            "In der Seitenleiste schaltest du den **⚡ Fast Mode** ein oder aus "
            "und wählst das Modell."
        )


def render_trip_form() -> bool:
    with st.form("trip_form"):
        col1, col2 = st.columns(2)

        with col1:
            st.text_input(
                "Reiseziel",
                key="input_destination",
                help="Stadt oder Ort, bei Mehrdeutigkeit mit Land, z. B. „Frankfurt (Oder)“ oder „Paris, Frankreich“."
            )
            st.number_input(
                "Reisedauer (Tage)",
                min_value=1,
                max_value=MAX_DAYS,
                step=1,
                key="input_days",
                help=f"1 bis {MAX_DAYS} Tage. Jeder Tag bekommt ein eigenes Gebiet der Stadt."
            )
            st.select_slider(
                "Tempo",
                options=list(PACE_OPTIONS),
                key="input_pace",
                help=" · ".join(f"{name}: {text}" for name, text in PACE_OPTIONS.items())
            )

        with col2:
            st.multiselect(
                "Interessen",
                options=list(INTEREST_TAGS),
                format_func=lambda interest: INTEREST_LABELS.get(interest, interest),
                key="input_interests",
                help="Mindestens ein Interesse. Die Orte werden ausgewogen auf alle Interessen verteilt."
            )
            st.text_area(
                "Einschränkungen",
                placeholder=(
                    "z. B. barrierefrei, mit Kindern, "
                    "keine Museen, kleines Budget"
                ),
                key="input_constraints",
                max_chars=MAX_CONSTRAINTS_LENGTH,
                help="Freitext für besondere Wünsche. Der Agent berücksichtigt sie bei der Auswahl."
            )

        return st.form_submit_button(
            "Reiseplan erstellen", #"Generate Itinerary",
            type="primary",
            width="stretch",
            help="Startet den Agenten. Im Fast Mode dauert das meist unter einer Minute."
        )


def handle_submit() -> None:
    inputs = clean_inputs(current_inputs())
    errors = validate_inputs(inputs)

    if errors:
        for message in errors:
            st.warning(message)
        return

    try:
        # Reiseziel zuerst prüfen: kostet nichts und spart einen
        # teuren Agenten-Lauf, wenn es den Ort nicht gibt
        with st.spinner(f"Suche „{inputs['destination']}“ …"):
            geocode_city(inputs["destination"])

        settings = agent_settings()
        mode = "⚡ Fast Mode" if settings.fast_mode else "gründlicher Modus"

        with st.status(f"Agent arbeitet ({mode}) …", expanded=True) as status:
            plan = generate_plan(
                inputs,
                settings,
                on_progress=status.write
            )

            status.update(label="Reiseroute erstellt", state="complete", expanded=False)

        record_search(plan)
        st.session_state["plan"] = plan

    except Exception as error:
        show_error(error, "Die Reiseroute konnte nicht erstellt werden")

    # Eingaben immer speichern, die Reiseroute nur bei Erfolg
    persist_state(inputs)


def render_current_plan() -> None:
    if not st.session_state["plan"]:
        st.info(
            "Fülle das Formular aus und klicke auf "
            "„Generate Itinerary“, um deine Reiseroute zu erstellen."
        )
        return

    if st.session_state.get("refine_done"):
        st.toast("Reiseroute angepasst", icon="✅")

    if st.session_state.get("feedback_toast"):
        st.toast(st.session_state.pop("feedback_toast"))

    render_plan(st.session_state["plan"])

    # Vergleich nur direkt nach einer Anpassung aufgeklappt zeigen
    st.session_state["refine_done"] = False

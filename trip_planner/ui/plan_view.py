"""Anzeige der Reiseroute: Tage, Stopps, Feedback, Vergleich und Anpassen."""

import json
import re
import time

import streamlit as st

from trip_planner.agent.openai_client import friendly_error
from trip_planner.config import DAY_BLOCKS, MAX_REQUEST_LENGTH
from trip_planner.errors import ItineraryParseError
from trip_planner.feedback import feedback_store
from trip_planner.planning.plans import plan_city_key
from trip_planner.planning.refinement import compact_day, refine_plan, undo_last_change
from trip_planner.ui.history_view import sync_history
from trip_planner.ui.map_view import render_map
from trip_planner.ui.session import agent_settings, persist_state
from trip_planner.ui.trace_view import render_trace


def show_error(error, action):

    # Unlesbare Modellantwort: Meldung plus Rohtext zum Nachsehen
    if isinstance(error, ItineraryParseError):
        st.error(f"{action}: {error}")

        if error.raw_output:
            with st.expander("Rohe Antwort des Modells"):
                st.code(error.raw_output, language="json")
        return

    st.error(f"{action}: {friendly_error(error)}")

# Reiseroute anzeigen


def on_feedback(city_key, stop, vote):

    # Callback: läuft vor dem Neuladen, damit die Zähler gleich stimmen
    feedback_store.record(city_key, stop, vote)
    st.session_state["feedback_toast"] = (
        f"{'👍' if vote == 'up' else '👎'} Feedback zu {stop['name']} gespeichert"
    )


def render_stop(stop, city_key=None, counts=None):
    if stop.get("url"):
        st.markdown(f"**[{stop['name']}]({stop['url']})**")
    else:
        st.markdown(f"**{stop['name']}**")

    category = stop.get("category", "").replace("_", " ")
    st.caption(f"📍 {category}")
    st.write(stop.get("why", ""))

    if city_key is None:
        return

    count = (counts or {}).get(stop["poi_id"], {"up": 0, "down": 0})

    with st.container(horizontal=True):
        for vote, icon in (("up", "👍"), ("down", "👎")):
            st.button(
                f"{icon} {count[vote]}",
                key=f"feedback_{vote}_{stop['poi_id']}",
                type="tertiary",
                help="Gefällt mir" if vote == "up" else "Gefällt mir nicht",
                on_click=on_feedback,
                args=(city_key, stop, vote)
            )


def render_feedback_stats(city_key, counts):
    events = feedback_store.load(city_key)

    with st.expander(f"📊 Feedback für {city_key.title()}"):
        if not counts:
            st.caption(
                "Noch kein Feedback für diese Stadt. Bewerte Orte mit "
                "👍 oder 👎, damit künftige Reiserouten besser passen."
            )
            return

        week_ago = time.time() - 7 * 24 * 3600

        col1, col2, col3 = st.columns(3)
        col1.metric("Bewertungen", len(events))
        col2.metric(
            "Letzte 7 Tage",
            sum(event["ts"] >= week_ago for event in events)
        )
        col3.metric("Bewertete Orte", len(counts))

        boosts = feedback_store.boost_map(city_key)

        st.dataframe(
            sorted(
                [
                    {
                        "Ort": entry["name"],
                        "Kategorie": entry["category"].replace("_", " "),
                        "👍": entry["up"],
                        "👎": entry["down"],
                        "Boost": round(boosts[poi_id], 2)
                    }
                    for poi_id, entry in counts.items()
                ],
                key=lambda row: row["Boost"],
                reverse=True
            ),
            hide_index=True,
            width="stretch"
        )

        st.caption(
            "Boost = +0,25 pro 👍 und −0,35 pro 👎. Er wird bei der "
            "nächsten POI-Suche zur Bewertung jedes Orts addiert."
        )


def stops_by_id(day):
    return {
        str(stop["poi_id"]): stop
        for block in DAY_BLOCKS
        for stop in day.get("blocks", {}).get(block, [])
    }


def render_day_column(day, highlight_ids, marker):
    for block, label in DAY_BLOCKS.items():
        stops = day.get("blocks", {}).get(block, []) if day else []
        names = [
            f"{marker} **{stop['name']}**"
            if str(stop["poi_id"]) in highlight_ids
            else stop["name"]
            for stop in stops
        ]
        st.markdown(f"*{label}:* " + (", ".join(names) or "–"))


def render_comparison(before, after):

    # Vorher/Nachher nur für Tage zeigen, die sich geändert haben
    before_days = {day["day"]: day for day in before.get("days", [])}
    unchanged = []

    for day in after.get("days", []):
        old_day = before_days.get(day["day"], {})

        if compact_day(old_day) == compact_day(day):
            unchanged.append(str(day["day"]))
            continue

        old_ids = set(stops_by_id(old_day))
        new_ids = set(stops_by_id(day))

        st.markdown(f"**Tag {day['day']}**")
        col_before, col_after = st.columns(2)

        with col_before:
            st.caption("Vorher")
            render_day_column(old_day, old_ids - new_ids, "➖")

        with col_after:
            st.caption("Nachher")
            render_day_column(day, new_ids - old_ids, "➕")

    if unchanged:
        st.caption(f"Unverändert: Tag {', '.join(unchanged)}")

    if before.get("summary") != after.get("summary"):
        st.markdown("**Zusammenfassung**")
        st.caption(f"Vorher: {before.get('summary', '')}")
        st.caption(f"Nachher: {after.get('summary', '')}")


def render_refinement(plan):
    st.subheader("✏️ Reiseroute anpassen")

    day_options = [0] + [day["day"] for day in plan["itinerary"]["days"]]

    with st.form("refine_form"):
        request = st.text_input(
            "Was soll sich ändern?",
            placeholder=(
                "z. B. mehr Outdoor, weniger Restaurants, "
                "ein Café zum Frühstück"
            ),
            max_chars=MAX_REQUEST_LENGTH,
            help=(
                "Beschreibe die Änderung in eigenen Worten. Bei „Nur Tag N "
                "neu planen“ bleiben alle anderen Tage garantiert gleich."
            )
        )

        target_day = st.selectbox(
            "Bereich",
            options=day_options,
            format_func=lambda day: (
                "Gesamte Reiseroute überarbeiten"
                if day == 0
                else f"Nur Tag {day} neu planen"
            )
        )

        submitted = st.form_submit_button("Anpassen", type="primary")

    if not submitted:
        return

    request = re.sub(r"\s+", " ", request).strip()

    if len(request) < 3:
        st.warning("Bitte beschreibe, was sich ändern soll.")
        return

    if len(request) > MAX_REQUEST_LENGTH:
        st.warning(
            f"Der Änderungswunsch darf höchstens {MAX_REQUEST_LENGTH} "
            "Zeichen lang sein."
        )
        return

    target_day = target_day or None
    label = (
        "Agent überarbeitet die Reiseroute …"
        if target_day is None
        else f"Agent plant Tag {target_day} neu …"
    )

    try:
        with st.status(label, expanded=True) as status:
            new_plan = refine_plan(
                plan,
                request,
                agent_settings(),
                target_day=target_day,
                on_progress=status.write
            )

            status.update(label="Reiseroute angepasst", state="complete", expanded=False)

    except Exception as error:
        show_error(error, "Die Reiseroute konnte nicht angepasst werden")
        return

    st.session_state["plan"] = new_plan
    persist_state()
    sync_history(new_plan)
    st.session_state["refine_done"] = True

    # Neu laden, damit die angepasste Reiseroute oben angezeigt wird
    st.rerun()


def render_plan(plan):
    itinerary = plan["itinerary"]
    inputs = plan["inputs"]
    days = itinerary.get("days", [])
    history = plan.get("history", [])
    last_change = plan.get("last_change")

    stop_count = sum(
        len(day["blocks"].get(block, []))
        for day in days
        for block in DAY_BLOCKS
    )

    st.header(f"🧭 {itinerary.get('destination', inputs['destination'])}")
    caption = (
        f"Erstellt am {plan['created_at'].replace('T', ' ')} · "
        f"Tempo: {inputs['pace']}"
    )

    if plan.get("updated_at"):
        caption += (
            f" · Version {len(history) + 1}, angepasst am "
            f"{plan['updated_at'].replace('T', ' ')}"
        )

    st.caption(caption)
    st.write(itinerary.get("summary", ""))

    # Keine passenden Orte: Hinweise statt einer leeren Route
    if stop_count == 0:
        st.warning(
            "Für diese Auswahl wurden keine passenden Orte gefunden. "
            "Das passiert vor allem bei kleinen Orten mit wenig "
            "OpenStreetMap-Daten. Versuche andere oder mehr Interessen, "
            "eine größere Stadt in der Nähe oder ergänze das Land "
            "beim Reiseziel."
        )

    # Letzte Anpassung: Wunsch, Vorher/Nachher und Rückgängig
    if last_change and history:
        scope = (
            "Gesamte Reiseroute"
            if last_change["target_day"] is None
            else f"Tag {last_change['target_day']}"
        )

        with st.expander(
            f"🔍 Letzte Anpassung ({scope}): „{last_change['request']}“",
            expanded=st.session_state.get("refine_done", False)
        ):
            if last_change.get("discarded_days"):
                st.info(
                    "Der Agent hat auch Tag "
                    f"{', '.join(map(str, last_change['discarded_days']))} "
                    "verändert. Diese Änderungen wurden verworfen."
                )

            render_comparison(history[-1]["itinerary"], itinerary)

    if history:
        if st.button(f"↩️ Letzte Anpassung rückgängig ({len(history)} ältere Versionen)"):
            st.session_state["plan"] = undo_last_change(plan)
            persist_state()
            sync_history(st.session_state["plan"])
            st.rerun()

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Tage", len(days))
    col2.metric("Stopps", stop_count)
    col3.metric("Gefundene POIs", plan["poi_count"])
    col4.metric("Quellen", len(plan["sources"]))

    # Ältere gespeicherte Reiserouten haben diesen Schlüssel noch nicht
    if plan.get("duplicate_stops"):
        st.info(
            f"{len(plan['duplicate_stops'])} doppelt eingeplante Orte "
            "wurden aus der Reiseroute entfernt."
        )

    if plan.get("moved_stops"):
        st.info(
            f"{len(plan['moved_stops'])} Orte wurden in den Tag "
            "verschoben, in dessen Gebiet sie liegen."
        )

    if plan["removed_stops"]:
        st.warning(
            f"{len(plan['removed_stops'])} nicht bestätigte Orte "
            "wurden aus der Reiseroute entfernt."
        )

    st.subheader("🗺️ Karte")
    render_map(days)

    # Feedback einmal pro Seitenaufbau laden
    city_key = plan_city_key(plan)
    counts = feedback_store.counts(city_key)

    for day in days:
        with st.container(border=True):
            st.subheader(f"Tag {day['day']}: {day.get('title', '')}")

            columns = st.columns(len(DAY_BLOCKS))

            for column, (block, label) in zip(columns, DAY_BLOCKS.items()):
                with column:
                    st.markdown(f"#### {label}")
                    stops = day["blocks"].get(block, [])

                    if not stops:
                        st.caption("Freie Zeit")

                    for stop in stops:
                        render_stop(stop, city_key, counts)

    render_feedback_stats(city_key, counts)

    render_refinement(plan)

    if itinerary.get("tips"):
        st.subheader("💡 Tipps")
        for tip in itinerary["tips"]:
            st.markdown(f"- {tip}")

    if plan["sources"]:
        st.subheader("📚 Quellen")
        for source in plan["sources"]:
            with st.expander(source["url"]):
                st.markdown(f"[Artikel öffnen]({source['url']})")
                for excerpt in source["excerpts"]:
                    st.caption(excerpt)

    export = {
        "inputs": inputs,
        "itinerary": itinerary,
        "sources": [source["url"] for source in plan["sources"]],
        "created_at": plan["created_at"]
    }

    st.download_button(
        "⬇️ Reiseroute als JSON herunterladen",
        data=json.dumps(export, ensure_ascii=False, indent=2),
        file_name=f"reiseroute_{inputs['destination'].lower().replace(' ', '_')}.json",
        mime="application/json"
    )

    render_trace(plan)

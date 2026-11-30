"""Suchverlauf in der Seitenleiste: frühere Reiserouten laden und löschen."""

import sqlite3

import streamlit as st

from trip_planner.history import history_store
from trip_planner.planning.plans import repair_plan
from trip_planner.ui.session import apply_inputs, persist_state

DB_ERROR_HINT = (
    "Der Suchverlauf (data/trips.db) ist nicht lesbar. "
    "Die Datei löschen, um ihn zurückzusetzen."
)


def record_search(plan: dict) -> None:

    # Neue Reiseroute im Verlauf speichern. Ein Datenbankfehler darf
    # die gerade erstellte Route nicht verhindern
    try:
        plan["history_id"] = history_store.add(plan)
    except sqlite3.Error:
        plan["history_id"] = None
        st.warning(f"Die Reiseroute wurde nicht im Suchverlauf gespeichert. {DB_ERROR_HINT}")


def sync_history(plan: dict | None) -> None:

    # Nach Anpassen oder Rückgängig: den Eintrag im Verlauf aktualisieren
    if not plan or plan.get("history_id") is None:
        return

    try:
        history_store.update_plan(plan["history_id"], plan)
    except sqlite3.Error:
        st.session_state["state_warning"] = (
            f"Die Änderung wurde nicht im Suchverlauf gespeichert. {DB_ERROR_HINT}"
        )


def on_load(entry_id: int) -> None:

    # Callback: läuft vor dem Rendern des Formulars, darum dürfen
    # hier die Eingabefelder gesetzt werden
    try:
        plan = repair_plan(history_store.get_plan(entry_id))
    except sqlite3.Error:
        plan = None

    if plan is None:
        st.session_state["state_warning"] = (
            "Dieser Eintrag im Suchverlauf ist beschädigt oder "
            "nicht mehr vorhanden."
        )
        return

    plan["history_id"] = entry_id

    apply_inputs(plan["inputs"])
    st.session_state["plan"] = plan
    st.session_state["refine_done"] = False
    persist_state()

    st.toast(f"Reiseroute für {plan['inputs']['destination']} geladen", icon="📂")


def on_ask_delete(entry_id: int) -> None:

    # Erster Klick auf „Löschen“: nur die Rückfrage anzeigen
    st.session_state["history_confirm_delete"] = entry_id


def on_cancel_delete() -> None:
    st.session_state["history_confirm_delete"] = None


def on_delete(entry_id: int) -> None:
    st.session_state["history_confirm_delete"] = None

    try:
        history_store.delete(entry_id)
    except sqlite3.Error:
        st.session_state["state_warning"] = (
            f"Der Eintrag konnte nicht gelöscht werden. {DB_ERROR_HINT}"
        )
        return

    # Die angezeigte Route bleibt, ist aber nicht mehr im Verlauf
    plan = st.session_state.get("plan")

    if plan and plan.get("history_id") == entry_id:
        st.session_state["plan"] = {**plan, "history_id": None}
        persist_state()

    st.toast("Eintrag gelöscht", icon="🗑️")


def render_history() -> None:
    try:
        entries = history_store.list()
    except sqlite3.Error:
        st.caption(DB_ERROR_HINT)
        return

    current_plan = st.session_state.get("plan") or {}
    current_id = current_plan.get("history_id")
    confirm_id = st.session_state.get("history_confirm_delete")

    with st.expander(f"🕘 Letzte Suchen ({len(entries)})", expanded=True):
        if not entries:
            st.caption("Noch keine Suchen. Jede erstellte Reiseroute erscheint hier.")
            return

        for entry in entries:
            pace = entry["inputs"].get("pace")
            marker = "▶ " if entry["id"] == current_id else ""
            date = (entry["updated_at"] or entry["created_at"]).replace("T", " ")
            date_label = "angepasst " + date if entry["updated_at"] else date

            # Text oben, Buttons darunter: die Seitenleiste ist zu
            # schmal für alles in einer Zeile
            st.markdown(
                f"{marker}**{entry['destination']}** · {entry['days']} "
                f"{'Tag' if entry['days'] == 1 else 'Tage'}"
                + (f" · {pace}" if pace else "")
            )
            st.caption(date_label)

            # Löschen erst nach Bestätigung: Rückfrage statt der Buttons
            if entry["id"] == confirm_id:
                st.warning("Diesen Eintrag wirklich löschen?")

                confirm_col, cancel_col = st.columns(2)

                confirm_col.button(
                    "Ja, löschen",
                    key=f"history_confirm_{entry['id']}",
                    type="primary",
                    on_click=on_delete,
                    args=(entry["id"],),
                    width="stretch"
                )
                cancel_col.button(
                    "Abbrechen",
                    key=f"history_cancel_{entry['id']}",
                    on_click=on_cancel_delete,
                    width="stretch"
                )
                continue

            load_col, delete_col = st.columns(2)

            load_col.button(
                "📂 Laden",
                key=f"history_load_{entry['id']}",
                on_click=on_load,
                args=(entry["id"],),
                width="stretch",
                help="Diese Reiseroute laden. Ersetzt die aktuelle Route und die Eingaben."
            )
            delete_col.button(
                "🗑️ Löschen",
                key=f"history_delete_{entry['id']}",
                on_click=on_ask_delete,
                args=(entry["id"],),
                width="stretch",
                help="Aus dem Suchverlauf löschen. Du wirst vorher gefragt."
            )

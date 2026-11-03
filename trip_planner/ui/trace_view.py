"""Execution Trace: Agenten-Schritte mit Status und Dauer."""

import streamlit as st

from trip_planner.agent.tools import describe_tool_call

TRACE_TYPES = {
    "model": "🧠 Modell",
    "search_pois": "📍 POI-Suche",
    "retrieve_guides": "📚 Wikivoyage"
}

TRACE_STATUS = {
    "success": "✅",
    "error": "❌",
    "skipped": "⏭️ übersprungen",
    "running": "…"
}


def render_trace(plan):
    trace = plan.get("trace") or []
    timing = plan.get("timing") or {}

    with st.expander("🔧 Agent Execution Trace"):
        if not trace:
            st.caption("Für diese Reiseroute ist kein Ablauf gespeichert.")
            return

        # Ältere Reiserouten haben noch keine Zeitmessung
        if timing:
            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Gesamtdauer", f"{timing.get('total_s', 0):.1f} s")
            col2.metric(
                "Modell",
                f"{timing.get('model_s', 0):.1f} s",
                help=f"{timing.get('model_calls', 0)} Aufrufe von {timing.get('model', '?')}"
            )
            col3.metric("Tools", f"{timing.get('tools_s', 0):.1f} s")
            col4.metric(
                "Modus",
                "Fast" if timing.get("fast_mode") else "Gründlich",
                help=f"Höchstens {timing.get('max_steps', '?')} Agenten-Schritte"
            )

        longest = max((entry.get("duration_s") or 0 for entry in trace), default=0) or 1

        tab_steps, tab_raw = st.tabs(["Ablauf", "Rohdaten"])

        with tab_steps:
            st.dataframe(
                [
                    {
                        "#": index,
                        "Typ": TRACE_TYPES.get(entry.get("tool"), entry.get("tool")),
                        "Beschreibung": entry.get("label") or describe_tool_call(
                            entry.get("tool", ""), entry.get("arguments", {})
                        ),
                        "Status": TRACE_STATUS.get(entry.get("status"), entry.get("status")),
                        "Ergebnisse": entry.get("result_count"),
                        "Dauer (s)": entry.get("duration_s"),
                        "Fehler": entry.get("error", "")
                    }
                    for index, entry in enumerate(trace, start=1)
                ],
                hide_index=True,
                width="stretch",
                column_config={
                    "Dauer (s)": st.column_config.ProgressColumn(
                        "Dauer (s)",
                        help="Balken im Verhältnis zum längsten Schritt",
                        format="%.1f s",
                        min_value=0,
                        max_value=longest
                    )
                }
            )

        with tab_raw:
            st.json(trace, expanded=False)

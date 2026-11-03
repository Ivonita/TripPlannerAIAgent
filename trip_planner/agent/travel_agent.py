"""Der Reiseplanungsagent: Agent-Loop über die OpenAI Responses API mit Tools."""

import json
import time
from collections.abc import Callable
from dataclasses import dataclass

from trip_planner.agent.openai_client import get_openai_client
from trip_planner.agent.prompts import BASE_INSTRUCTIONS, MODE_INSTRUCTIONS
from trip_planner.agent.response_parsing import check_final_response
from trip_planner.agent.schemas import AGENT_TOOLS, ITINERARY_FORMAT
from trip_planner.agent.tool_state import ToolState
from trip_planner.agent.tools import describe_tool_call, execute_tool
from trip_planner.config import (
    AGENT_TIMEOUT_S,
    DEFAULT_MODEL,
    FAST_MODE_MAX_STEPS,
    FAST_MODE_TOOL_BUDGET,
    OPENAI_TIMEOUT_S,
)
from trip_planner.errors import AgentTimeoutError


@dataclass(frozen=True)
class AgentSettings:
    """Einstellungen aus der Seitenleiste für einen Agenten-Lauf."""

    model: str = DEFAULT_MODEL
    fast_mode: bool = True
    max_steps: int = 10
    timeout_s: int = AGENT_TIMEOUT_S

    @property
    def effective_max_steps(self) -> int:

        # Fast Mode: weniger Schritte für schnellere Ergebnisse
        return min(self.max_steps, FAST_MODE_MAX_STEPS) if self.fast_mode else self.max_steps


@dataclass
class AgentResult:
    """Rohe Antwort des Modells plus alles, was die Tools gesammelt haben."""

    answer: str
    tool_state: ToolState


class TravelAgent:
    """Führt den Agent-Loop aus: Modell aufrufen, Tools ausführen, wiederholen."""

    def __init__(
            self,
            settings: AgentSettings = AgentSettings(),
            client=None,
            on_progress: Callable[[str], None] | None = None
    ):
        self.settings = settings
        # Client kann für Tests übergeben werden; sonst erst in run() erzeugen
        self.client = client
        self.on_progress = on_progress
        self.instructions = BASE_INSTRUCTIONS + MODE_INSTRUCTIONS[settings.fast_mode]

    def run(self, user_request: str, tool_state: ToolState) -> AgentResult:

        if self.client is None:
            self.client = get_openai_client()

        settings = self.settings
        max_steps = settings.effective_max_steps

        tool_state.min_limit = 40 if settings.fast_mode else 30
        tool_state.timing = {"model_s": 0.0, "tools_s": 0.0}

        self._tool_state = tool_state
        self._started = time.monotonic()
        self._model_calls = 0
        self._tool_calls_used = {}

        self._notify("Agent analysiert die Anfrage …")

        response = self._call_model("Anfrage analysieren", input=user_request)

        # Agent Loop
        for step in range(max_steps + 1):

            function_calls = [
                item for item in response.output
                if item.type == "function_call"
            ]

            # Keine weiteren Tool-Aufrufe:
            # Der Agent hat seine Antwort erstellt.
            if not function_calls:
                break

            if step == max_steps:
                raise RuntimeError(
                    "Maximale Anzahl an Agent-Schritten erreicht."
                )

            tool_outputs = [
                self._run_tool_call(tool_call, step)
                for tool_call in function_calls
            ]

            self._notify("Agent wertet die Ergebnisse aus …")

            # Tool-Ergebnisse an das Modell zurückgeben
            response = self._call_model(
                "Ergebnisse auswerten",
                previous_response_id=response.id,
                input=tool_outputs
            )

        else:
            raise RuntimeError(
                f"Agent hat das maximale Limit von {max_steps} "
                "Schritten erreicht."
            )

        timing = tool_state.timing
        timing.update({
            "total_s": round(time.monotonic() - self._started, 2),
            "model_s": round(timing["model_s"], 2),
            "tools_s": round(timing["tools_s"], 2),
            "model_calls": self._model_calls,
            "model": settings.model,
            "fast_mode": settings.fast_mode,
            "max_steps": max_steps
        })

        check_final_response(response)

        return AgentResult(answer=response.output_text, tool_state=tool_state)

    # Interne Schritte

    def _notify(self, message: str) -> None:

        # Fortschritt an die UI melden (optional)
        if self.on_progress:
            self.on_progress(message)

    def _call_model(self, label: str, **kwargs):

        # Gesamtzeit begrenzen, damit die App nicht minutenlang hängt
        timeout_s = self.settings.timeout_s
        remaining = timeout_s - (time.monotonic() - self._started)

        if remaining <= 0:
            raise AgentTimeoutError(
                f"Der Agent hat länger als {timeout_s} Sekunden "
                "gebraucht und wurde abgebrochen. Aktiviere den Fast Mode "
                "oder versuche es mit weniger Tagen noch einmal."
            )

        call_started = time.perf_counter()

        # instructions und text-Format bei jedem Aufruf mitgeben:
        # previous_response_id übernimmt die instructions nicht.
        response = self.client.responses.create(
            model=self.settings.model,
            instructions=self.instructions,
            tools=AGENT_TOOLS,
            tool_choice="auto",
            text={"format": ITINERARY_FORMAT},
            timeout=min(OPENAI_TIMEOUT_S, remaining),
            **kwargs
        )

        duration = time.perf_counter() - call_started
        self._tool_state.timing["model_s"] += duration
        self._model_calls += 1

        self._tool_state.trace.append({
            "step": self._model_calls,
            "tool": "model",
            "label": label,
            "status": "success",
            "duration_s": round(duration, 2)
        })

        self._notify(f"↳ {label}: {duration:.1f} s")

        return response

    def _run_tool_call(self, tool_call, step: int) -> dict:
        tool_state = self._tool_state
        tool_name = tool_call.name

        # Kaputte Argumente nicht abstürzen lassen,
        # sondern dem Modell als Fehler zurückmelden
        try:
            arguments = json.loads(tool_call.arguments or "{}")
        except json.JSONDecodeError:
            arguments = {}

        trace_entry = {
            "step": step + 1,
            "tool": tool_name,
            "label": describe_tool_call(tool_name, arguments),
            "arguments": arguments,
            "status": "running"
        }

        tool_state.trace.append(trace_entry)

        self._notify(f"Schritt {step + 1}: {trace_entry['label']}")

        tool_started = time.perf_counter()
        self._tool_calls_used[tool_name] = self._tool_calls_used.get(tool_name, 0) + 1

        try:
            # Fast Mode: weitere Aufrufe nicht ausführen,
            # sondern den Agenten zum Planen auffordern
            budget = FAST_MODE_TOOL_BUDGET.get(tool_name)

            if self.settings.fast_mode and budget and self._tool_calls_used[tool_name] > budget:
                trace_entry["status"] = "skipped"
                trace_entry["result_count"] = 0

                output = {
                    "success": False,
                    "error": (
                        f"Fast Mode: {tool_name} wurde bereits aufgerufen. "
                        "Plane jetzt mit den vorhandenen Ergebnissen."
                    )
                }

                self._notify("↳ übersprungen (Fast Mode)")

            else:
                result = execute_tool(
                    tool_name=tool_name,
                    arguments=arguments,
                    tool_state=tool_state
                )

                trace_entry["status"] = "success"
                trace_entry["result_count"] = (
                    len(result)
                    if isinstance(result, list)
                    else len(result.get("pois", []))
                    if isinstance(result, dict)
                    else 0
                )

                output = {
                    "success": True,
                    "data": result
                }

                self._notify(
                    f"↳ {trace_entry['result_count']} Ergebnisse "
                    f"({time.perf_counter() - tool_started:.1f} s)"
                )

        except Exception as error:

            trace_entry["status"] = "error"
            trace_entry["error"] = str(error)

            self._notify(f"↳ Fehler: {error}")

            output = {
                "success": False,
                "error": str(error)
            }

        duration = time.perf_counter() - tool_started
        trace_entry["duration_s"] = round(duration, 2)
        tool_state.timing["tools_s"] += duration

        return {
            "type": "function_call_output",
            "call_id": tool_call.call_id,
            "output": json.dumps(
                output,
                ensure_ascii=False,
                default=str
            )
        }

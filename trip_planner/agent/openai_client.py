"""OpenAI-Client erstellen und dessen Fehler verständlich übersetzen."""

import os

import openai
from openai import OpenAI

from trip_planner.config import OPENAI_TIMEOUT_S


def get_openai_client():
    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        raise ValueError(
            "Der OpenAI API Key fehlt. Trage OPENAI_API_KEY in "
            ".env.local ein und starte die App neu."
        )

    # Das SDK wiederholt Rate-Limits (429), Serverfehler und Timeouts
    # selbst mit exponentiellem Backoff
    return OpenAI(
        api_key=api_key,
        timeout=OPENAI_TIMEOUT_S,
        max_retries=3
    )


def friendly_error(error):

    # Technische Fehler in verständliche Meldungen übersetzen
    if isinstance(error, openai.AuthenticationError):
        return "Der OpenAI API Key ist ungültig. Prüfe OPENAI_API_KEY in .env.local."

    if isinstance(error, openai.RateLimitError):
        return (
            "OpenAI meldet zu viele Anfragen oder ein aufgebrauchtes "
            "Guthaben. Warte kurz oder prüfe dein OpenAI-Konto."
        )

    if isinstance(error, openai.NotFoundError):
        return f"Das OpenAI-Modell wurde nicht gefunden. Prüfe den Modellnamen. ({error})"

    if isinstance(error, openai.APITimeoutError):
        return "OpenAI hat nicht rechtzeitig geantwortet. Bitte versuche es noch einmal."

    if isinstance(error, openai.APIConnectionError):
        return "Keine Verbindung zu OpenAI. Prüfe deine Internetverbindung."

    if isinstance(error, openai.APIStatusError):
        return f"OpenAI hat einen Fehler gemeldet (HTTP {error.status_code}): {error.message}"

    return str(error)

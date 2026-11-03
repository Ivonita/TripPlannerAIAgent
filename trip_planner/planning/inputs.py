"""Nutzereingaben prüfen, bereinigen und in eine Anfrage für den Agenten umwandeln."""

import re

from trip_planner.config import (
    MAX_CONSTRAINTS_LENGTH,
    MAX_DAYS,
    PACE_OPTIONS,
)
from trip_planner.pois.tags import INTEREST_TAGS


def validate_inputs(inputs):
    errors = []
    destination = inputs["destination"].strip()

    if not destination:
        errors.append("Bitte gib ein Reiseziel ein.")

    elif len(destination) < 2 or len(destination) > 100:
        errors.append("Das Reiseziel muss zwischen 2 und 100 Zeichen lang sein.")

    elif not re.search(r"[^\W\d_]", destination):
        errors.append("Das Reiseziel muss mindestens einen Buchstaben enthalten.")

    if not isinstance(inputs["days"], int) or not 1 <= inputs["days"] <= MAX_DAYS:
        errors.append(f"Die Reisedauer muss zwischen 1 und {MAX_DAYS} Tagen liegen.")

    if inputs["pace"] not in PACE_OPTIONS:
        errors.append("Bitte wähle ein gültiges Tempo.")

    if not inputs["interests"]:
        errors.append("Bitte wähle mindestens ein Interesse aus.")

    elif not set(inputs["interests"]) <= set(INTEREST_TAGS):
        errors.append("Mindestens ein Interesse ist ungültig.")

    if len(inputs["constraints"]) > MAX_CONSTRAINTS_LENGTH:
        errors.append(
            f"Die Einschränkungen dürfen höchstens "
            f"{MAX_CONSTRAINTS_LENGTH} Zeichen lang sein."
        )

    return errors


def clean_inputs(inputs):

    # Steuerzeichen entfernen und Leerraum vereinheitlichen
    def clean(text):
        return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]", " ", text)).strip()

    return {
        **inputs,
        "destination": clean(inputs["destination"]),
        "constraints": clean(inputs["constraints"])
    }


def build_user_request(inputs):
    interests = ", ".join(inputs["interests"])
    constraints = inputs["constraints"].strip() or "keine"

    return (
        f"Reiseziel: {inputs['destination']}\n"
        f"Reisedauer: {inputs['days']} Tage\n"
        f"Tempo: {inputs['pace']} ({PACE_OPTIONS[inputs['pace']]})\n"
        f"Interessen: {interests}\n"
        f"Einschränkungen und Wünsche: {constraints}"
    )

"""Kleine Helfer zum Vergleichen von Namen."""

import re


def normalize_name(name):
    return re.sub(r"['’`´]", "", name.lower()).strip()


def make_city_key(city):

    # Gleiche Stadt, gleicher Schlüssel: "Berlin,  Deutschland" → "berlin, deutschland"
    return re.sub(r"\s+", " ", city).strip().lower()

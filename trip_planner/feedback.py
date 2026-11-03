"""Nutzer-Feedback (👍/👎) zu POIs speichern und in Ranking-Boosts umrechnen."""

import json
import time
from pathlib import Path

from trip_planner.config import FEEDBACK_PATH, FEEDBACK_WEIGHTS


class FeedbackStore:
    """Feedback-Ereignisse als JSONL-Datei, getrennt nach Stadt (city_key)."""

    def __init__(self, path: Path, weights: dict[str, float] = FEEDBACK_WEIGHTS):
        self.path = path
        self.weights = weights

    def record(self, city_key: str, stop: dict, vote: str) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)

        feedback_event = {
            "ts": time.time(),
            "city_key": city_key,
            "poi_id": stop["poi_id"],
            "poi_name": stop.get("name", ""),
            "category": stop.get("category", ""),
            "vote": vote
        }

        with open(self.path, "a", encoding="utf-8") as file:
            file.write(json.dumps(feedback_event, ensure_ascii=False) + "\n")

    def load(self, city_key: str | None = None) -> list[dict]:
        events = []

        try:
            with open(self.path, encoding="utf-8") as file:
                for line in file:
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        continue  # kaputte Zeile überspringen

                    if event.get("vote") not in self.weights:
                        continue

                    if city_key is None or event.get("city_key") == city_key:
                        events.append(event)

        except FileNotFoundError:
            pass

        return events

    def counts(self, city_key: str) -> dict[str, dict]:

        # {poi_id: {"up": n, "down": n, "name": ..., "category": ...}}
        counts = {}

        for event in self.load(city_key):
            entry = counts.setdefault(event["poi_id"], {
                "up": 0,
                "down": 0,
                "name": event.get("poi_name", ""),
                "category": event.get("category", "")
            })
            entry[event["vote"]] += 1

        return counts

    def boost_map(self, city_key: str) -> dict[str, float]:
        return {
            poi_id: (
                entry["up"] * self.weights["up"]
                + entry["down"] * self.weights["down"]
            )
            for poi_id, entry in self.counts(city_key).items()
        }


# Gemeinsame Instanz für App und POI-Suche
feedback_store = FeedbackStore(FEEDBACK_PATH)

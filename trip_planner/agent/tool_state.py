"""Gemeinsamer Zustand eines Agenten-Laufs: gefundene POIs, RAG-Abschnitte, Trace."""

import math
from dataclasses import dataclass, field

import numpy as np
from sklearn.cluster import KMeans


@dataclass
class ToolState:
    """Alles, was die Tools während eines Agenten-Laufs sammeln."""

    days: int = 1                                         # Anzahl der Reisetage = Anzahl der Zonen
    pois: list[dict] = field(default_factory=list)        # Alle gefundenen OpenStreetMap-Orte
    chunks: list[dict] = field(default_factory=list)      # Alle abgerufenen Wikivoyage-Textabschnitte
    city_metadata: dict = field(default_factory=dict)     # Informationen über die Stadt
    trace: list[dict] = field(default_factory=list)       # Verlauf aller Agent-Schritte
    zone_centers: np.ndarray | None = None                # Mittelpunkte der Tageszonen
    lon_scale: float | None = None                        # Umrechnung Längengrad → Abstand
    min_limit: int = 40                                   # Mindestanzahl POIs pro Suche
    timing: dict = field(default_factory=dict)            # Zeitmessung für den Trace-Viewer

    # Orte in räumliche Tageszonen aufteilen

    def assign_zones(self, pois: list[dict]) -> None:

        if not pois:
            return

        # Längengrade werden zum Pol hin schmaler: einmal festlegen,
        # damit alle Suchen mit demselben Maßstab arbeiten
        if self.lon_scale is None:
            mean_lat = sum(poi["lat"] for poi in pois) / len(pois)
            self.lon_scale = math.cos(math.radians(mean_lat))

        points = np.array([
            [poi["lat"], poi["lon"] * self.lon_scale]
            for poi in pois
        ])

        # Zonen nur bei der ersten Suche berechnen, damit sie stabil bleiben,
        # wenn der Agent search_pois mehrmals aufruft
        if self.zone_centers is None:
            zone_count = min(self.days, len(pois))

            kmeans = KMeans(
                n_clusters=zone_count,
                n_init=10,
                random_state=0
            ).fit(points)

            # Zonen von West nach Ost nummerieren
            order = np.argsort(kmeans.cluster_centers_[:, 1])
            self.zone_centers = kmeans.cluster_centers_[order]

        # Jeder Ort gehört zur nächstgelegenen Zonenmitte.
        # Dadurch überschneiden sich die Zonen nicht.
        centers = self.zone_centers
        distances = ((points[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)

        for poi, zone in zip(pois, distances.argmin(axis=1)):
            poi["zone"] = int(zone) + 1

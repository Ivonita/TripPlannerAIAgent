"""Eigene Fehlertypen mit verständlichen Meldungen für die Oberfläche."""

# Eigene Fehlertypen mit verständlichen Meldungen


class ServiceError(RuntimeError):
    """Ein externer Dienst (OSM, Wikivoyage) war nicht erreichbar."""


class LocationNotFoundError(ValueError):
    """Das Reiseziel wurde beim Geocoding nicht gefunden."""


class ItineraryParseError(ValueError):
    """Die Antwort des Modells ist keine gültige Reiseroute."""

    def __init__(self, message, raw_output=""):
        super().__init__(message)
        self.raw_output = raw_output


class AgentTimeoutError(TimeoutError):
    """Der Agent hat insgesamt zu lange gebraucht."""

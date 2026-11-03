"""HTTP-Anfragen an externe Dienste mit Retries und exponentiellem Backoff."""

import time

import requests

from trip_planner.config import OSM_USER_AGENT
from trip_planner.errors import ServiceError

# HTTP-Anfragen mit Retry-Logik


def retry_delay(response, attempt):

    # Bei Rate-Limits sagt der Server oft selbst, wie lange wir warten sollen
    retry_after = response.headers.get("Retry-After") if response is not None else None

    if retry_after and retry_after.isdigit():
        return min(int(retry_after), 10)

    # Sonst exponentiell: 1 s, 2 s, 4 s …
    return 2 ** attempt


def api_request(
        method,
        url,
        params=None,
        data=None,
        timeout=25,
        attempts=3,
        service="OpenStreetMap"
):
    headers = {
        "User-Agent": OSM_USER_AGENT
    }

    last_error = None

    for attempt in range(attempts):
        response = None

        try:
            response = requests.request(
                method=method,
                url=url,
                params=params,
                data=data,
                timeout=timeout,
                headers=headers,
            )

            response.raise_for_status()
            return response

        except requests.Timeout:
            last_error = f"keine Antwort nach {timeout} s"

        except requests.ConnectionError:
            last_error = "keine Verbindung (Internet prüfen)"

        except requests.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else None

            if status == 429:
                last_error = "zu viele Anfragen (Rate-Limit)"

            elif status is not None and status >= 500:
                last_error = f"Server überlastet (HTTP {status})"

            else:
                # Andere 4xx-Fehler sind durch einen erneuten
                # Versuch nicht zu beheben
                raise ServiceError(
                    f"{service} hat die Anfrage abgelehnt (HTTP {status})."
                ) from exc

        if attempt < attempts - 1:
            time.sleep(retry_delay(response, attempt))

    raise ServiceError(
        f"{service} ist gerade nicht erreichbar: {last_error}. "
        f"Bitte versuche es in ein paar Minuten noch einmal."
    )


def parse_json_response(response, service):
    try:
        return response.json()
    except ValueError as error:
        raise ServiceError(
            f"{service} hat eine ungültige Antwort geliefert "
            "(kein JSON). Bitte versuche es später noch einmal."
        ) from error

# 🧭 AI Travelplanner

Ein KI-Agent, der personalisierte Reiserouten plant. Er sucht echte Orte in **OpenStreetMap**, liest Reisetipps auf **Wikivoyage** (RAG) und erstellt daraus einen Tagesplan mit Vormittag, Nachmittag und Abend. Die Oberfläche ist eine **Streamlit**-App mit interaktiver Karte, Anpassung per Texteingabe und Feedback, das künftige Vorschläge verbessert.

---

## Inhalt

- [Funktionen](#funktionen)
- [So funktioniert der Agent](#so-funktioniert-der-agent)
- [Installation](#installation)
- [App starten](#app-starten)
- [Bedienung](#bedienung)
- [Einstellungen](#einstellungen)
- [Gespeicherte Daten](#gespeicherte-daten)
- [Projektstruktur](#projektstruktur)
- [Konfiguration im Code](#konfiguration-im-code)
- [Fehlerbehandlung](#fehlerbehandlung)
- [Fehlerbehebung](#fehlerbehebung)
- [Grenzen](#grenzen)
- [Datenquellen und Lizenzen](#datenquellen-und-lizenzen)

---

## Funktionen

### Reiseplanung
- **Eingaben:** Reiseziel, Reisedauer (1–7 Tage), Tempo (Entspannt / Ausgewogen / Intensiv), Interessen und freie Einschränkungen, z. B. „barrierefrei“ oder „mit Kindern“.
- **Interessen:** 🌳 Natur & Outdoor, 🍽️ Essen & Trinken, 👨‍👩‍👧 Familie, 🎨 Kunst, 🛍️ Shopping.
- **Tagesstruktur:** Jeder Tag hat die Blöcke Vormittag, Nachmittag und Abend. Jeder Stopp zeigt Name, Kategorie und eine Begründung, warum er passt.
- **Nur echte Orte:** Der Agent darf nur Orte aus der OpenStreetMap-Suche verwenden. Erfundene Orte werden nach der Generierung automatisch entfernt.
- **Räumliche Tageszonen:** Die gefundenen Orte werden per K-Means in so viele Gebiete geteilt, wie die Reise Tage hat. Die Orte eines Tages liegen dadurch nah beieinander, und die Gebiete überschneiden sich nicht.
- **Quellen:** Genutzte Wikivoyage-Artikel stehen mit den abgerufenen Textausschnitten unter der Route.

### Qualitätsfilter für Orte
- **Keine Ketten:** Nur lokale Cafés und Restaurants. Ketten wie Starbucks oder McDonald's werden über OSM-Marken-Tags (`brand`, `brand:wikidata`) und eine Namensliste aussortiert.
- **Keine namenlosen Orte:** Orte ohne Namen werden ausgefiltert.
- **Keine Duplikate:** Kein Ort kommt doppelt vor, auch wenn OSM ihn zweimal führt, z. B. als Punkt und als Gebäude.
- **Kunst = Kunstmuseen:** Museen zählen nur, wenn sie als Kunstmuseum getaggt sind, nach Kunst klingen („Galerie“, „Kunst“ …) oder in `KNOWN_ART_MUSEUMS` stehen.
- **Ausgewogene Auswahl:** Die Orte werden gleichmäßig auf alle gewählten Interessen verteilt.

### Interaktive Karte (PyDeck)
- **Darstellung:** Punkte für jeden Stopp, Linien in zeitlicher Reihenfolge und Nummern für die Reihenfolge. Jeder Tag hat eine eigene Farbe.
- **Steuerung:** Tagesfilter (ein Tag oder die ganze Reise), heller oder dunkler Kartenstil, automatischer Zoom auf die Stopps.
- **Bedienung:** Sanftes Zoomen per Mausrad oder Trackpad, Tooltips mit Name, Kategorie, Tag und Block.

### Anpassen der Route
- **Per Texteingabe:** z. B. „mehr Outdoor“ oder „ein Café zum Frühstück“.
- **Gesamte Route** überarbeiten oder **nur einen Tag neu planen**. Beim Neuplanen eines Tages prüft der Code, dass alle anderen Tage exakt gleich bleiben.
- **Vergleich:** Vorher/Nachher-Ansicht der geänderten Tage, neue Orte mit ➕, entfernte mit ➖.
- **Versionen:** Bis zu 10 ältere Versionen mit **Rückgängig**-Button.

### Feedback
- **Bewerten:** 👍 / 👎 an jedem Stopp.
- **Wirkung:** Jede Bewertung verschiebt das Ranking bei künftigen Suchen in **derselben Stadt**: +0,25 pro 👍, −0,35 pro 👎.
- **Statistik:** Bewertungen insgesamt, in den letzten 7 Tagen und eine Tabelle mit Boost je Ort.

### Performance und Bedienkomfort
- **⚡ Fast Mode:** Eine breite POI-Suche, höchstens eine Wikivoyage-Suche, maximal 5 Schritte. Zusätzliche Tool-Aufrufe werden im Code übersprungen, nicht nur per Anweisung.
- **Caching:** Geocoding und Wikivoyage-Indizes 24 Stunden, POI-Suchen 30 Minuten.
- **Fortschritt:** Statusanzeige während der Agent arbeitet, mit jedem Schritt und seiner Dauer.
- **Execution Trace:** Alle Schritte mit Typ, Status, Ergebnissen und Dauer, dazu Gesamtzeit, Modell- und Tool-Zeit.
- **Seitenleiste:** Fast Mode, Modell, maximale Schritte, Zeitlimit und Cache leeren.
- **Hilfe:** Tooltips an allen Eingabefeldern und eine kurze Anleitung „So funktioniert's“.

### Robustheit
- **Speichern:** Route, Eingaben und Einstellungen überleben Seiten-Reloads (`data/app_state.json`).
- **Suchverlauf:** Jede erstellte Route landet in einer SQLite-Datenbank (`data/trips.db`). In der Seitenleiste unter „🕘 Letzte Suchen“ lassen sich frühere Routen samt Eingaben wieder laden oder löschen. Anpassungen an einer geladenen Route werden im Verlauf mitgespeichert.
- **Fehler:** Verständliche Meldungen statt Abstürzen, siehe [Fehlerbehandlung](#fehlerbehandlung).

---

## So funktioniert der Agent

```
Eingaben ──► Prüfung ──► Geocoding (Nominatim)
                              │
                              ▼
                ┌──── OpenAI Agent Loop (Responses API) ────┐
                │                                           │
                │  Tool search_pois ──► Overpass (OSM)      │
                │     Filter, Feedback-Ranking, Tageszonen  │
                │                                           │
                │  Tool retrieve_guides ──► Wikivoyage      │
                │     Chunking + TF-IDF + Kosinus (RAG)     │
                │                                           │
                └──────────────► JSON-Reiseroute ◄──────────┘
                                         │
                                         ▼
         Validierung: nur echte POIs, keine Duplikate, Tageszonen
                                         │
                                         ▼
            Anzeige: Karte, Tage, Quellen, Feedback, Trace
```

1. **Prüfung:** Die Eingaben werden geprüft, und das Reiseziel wird über Nominatim gesucht. Gibt es den Ort nicht, bricht die App ab, bevor OpenAI aufgerufen wird.
2. **Tools:** Der Agent (OpenAI Responses API mit Function Calling) entscheidet selbst, wann er die beiden Tools aufruft:
   - **`search_pois`** sucht Orte über die Overpass API, filtert und rankt sie und teilt sie in Tageszonen ein.
   - **`retrieve_guides`** lädt den passenden Wikivoyage-Artikel, teilt ihn in Abschnitte, berechnet TF-IDF-Vektoren und gibt die ähnlichsten Abschnitte zurück.
3. **Antwort:** Das Modell antwortet über **Structured Output** in einem festen JSON-Schema (Tage → Blöcke → Stopps).
4. **Validierung:** `validate_itinerary` entfernt unbekannte und doppelte Orte, ergänzt echte Daten (Name, Kategorie, Koordinaten, Link) und verschiebt Orte bei Bedarf in den Tag ihrer Zone.

---

## Installation

### Voraussetzungen
- **Python 3.11**
- Ein **OpenAI API Key** mit Zugriff auf das gewählte Modell
- Internetzugang (OpenStreetMap, Wikivoyage, OpenAI)

### 1. Virtuelle Umgebung anlegen

Falls `.venv/` noch nicht existiert:

```bash
python3.11 -m venv .venv
```

### 2. Abhängigkeiten installieren

```bash
.venv/bin/pip install -r requirements.txt
```

Die wichtigsten Pakete: `streamlit`, `openai`, `scikit-learn`, `numpy`, `pydeck`, `requests`, `python-dotenv`. Alle Versionen sind in `requirements.txt` festgelegt.

### 3. OpenAI API Key eintragen

Lege im Projektordner eine Datei `.env.local` an:

```
OPENAI_API_KEY=sk-...
```

Die App lädt diese Datei beim Start. **`.env.local` niemals weitergeben oder in ein Repository einchecken.**

---

## App starten

```bash
.venv/bin/streamlit run main.py
```

Streamlit öffnet die App im Browser, meist unter http://localhost:8501.

---

## Bedienung

1. **Formular ausfüllen:** Reiseziel, Dauer, Tempo, Interessen und optional Einschränkungen. Bei mehrdeutigen Orten das Land ergänzen, z. B. „Paris, Frankreich“.
2. **Generate Itinerary** klicken. Die Statusanzeige zeigt, was der Agent gerade tut.
3. **Ergebnis ansehen:**
   - Karte mit Tagesfilter
   - Tage mit Vormittag, Nachmittag und Abend
   - Tipps und Quellen aus Wikivoyage
   - Execution Trace mit Zeiten
4. **Anpassen:** Unter „✏️ Reiseroute anpassen“ einen Wunsch eingeben und „Gesamte Reiseroute“ oder „Nur Tag N“ wählen. Mit **↩️ Rückgängig** geht es zur vorherigen Version zurück.
5. **Bewerten:** 👍 / 👎 an den Stopps verbessert künftige Routen für diese Stadt.
6. **Exportieren:** „⬇️ Reiseroute als JSON herunterladen“.
7. **Frühere Suchen:** In der Seitenleiste unter „🕘 Letzte Suchen“ mit 📂 eine frühere Route laden (Route und Formular werden ersetzt) oder mit 🗑️ aus dem Verlauf löschen.

> **Hinweis:** „Generate Itinerary“ ersetzt die angezeigte Route. Die vorherige bleibt im Suchverlauf erhalten.

---

## Einstellungen

Die Seitenleiste ⚙️ speichert alle Änderungen automatisch.

| Einstellung | Standard | Bedeutung |
|---|---|---|
| ⚡ Fast Mode | an | Eine POI-Suche (mind. 40 Orte), höchstens eine Wikivoyage-Suche, max. 5 Schritte. Aus: 2–3 gezielte Suchen (mind. 30 Orte je Suche). |
| Modell | `gpt-6-luna` | OpenAI-Modell für den Agenten. Eigene Modellnamen können eingetippt werden. |
| Max. Agenten-Schritte | 10 | Obergrenze für Tool-Runden im gründlichen Modus (2–15). |
| Zeitlimit | 180 s | Danach bricht der Agent ab (60–300 s). Jeder einzelne OpenAI-Aufruf hat zusätzlich 60 s. |
| 🧹 Cache leeren | – | Löscht zwischengespeicherte Geocoding-, POI- und Wikivoyage-Daten. |

---

## Gespeicherte Daten

Alles liegt lokal im Ordner `data/`, der beim ersten Speichern angelegt wird.

| Datei | Inhalt |
|---|---|
| `data/app_state.json` | Letzte Eingaben, Einstellungen und die aktuelle Route samt Versionen, gefundenen Orten und Tageszonen |
| `data/feedback.jsonl` | Eine Zeile pro Bewertung: `ts`, `city_key`, `poi_id`, `poi_name`, `category`, `vote` |
| `data/trips.db` | SQLite-Suchverlauf, Tabelle `searches`: `id`, `user_id`, `created_at`, `updated_at`, `destination`, `days`, `inputs` (JSON), `plan` (JSON, ganze Route) |

Zum Zurücksetzen die jeweilige Datei löschen. Ist `app_state.json` beschädigt, startet die App trotzdem und verwirft die kaputte Route mit einem Hinweis. Ist `trips.db` nicht lesbar, zeigt die Seitenleiste einen Hinweis, und neue Routen werden trotzdem angezeigt.

---

## Projektstruktur

```
TripPlannerAIAgent/
├── main.py                    # Einstiegspunkt: .env.local laden, Seite konfigurieren, App starten
├── trip_planner/
│   ├── config.py              # Pfade, URLs, Limits, Standardwerte
│   ├── errors.py              # Eigene Fehlertypen
│   ├── http_client.py         # HTTP mit Retries und Backoff
│   ├── geocoding.py           # Nominatim
│   ├── text_utils.py          # Namen normalisieren, Stadtschlüssel
│   ├── feedback.py            # FeedbackStore (👍/👎 als JSONL)
│   ├── storage.py             # AppStateStore (app_state.json)
│   ├── history.py             # SearchHistoryStore (Suchverlauf in trips.db, SQLite)
│   ├── pois/                  # POI-Suche über OpenStreetMap
│   │   ├── tags.py            #   Interessen → OSM-Tags, Ketten- und Kunstmuseum-Filter
│   │   ├── overpass.py        #   Overpass-Abfrage
│   │   └── search.py          #   Ranking mit Feedback, ausgewogene Auswahl
│   ├── rag/
│   │   └── wikivoyage.py      # Artikel laden, Chunking, TF-IDF, Retrieval
│   ├── agent/                 # Der Reiseplanungsagent
│   │   ├── travel_agent.py    #   TravelAgent, AgentSettings, AgentResult
│   │   ├── tool_state.py      #   ToolState (gesammelte POIs, Trace, Tageszonen)
│   │   ├── tools.py           #   Tools ausführen
│   │   ├── schemas.py         #   Tool-Definitionen, JSON-Schema der Route
│   │   ├── prompts.py         #   System-Prompt und Modus-Anweisungen
│   │   ├── openai_client.py   #   OpenAI-Client, verständliche Fehler
│   │   └── response_parsing.py#   Antwort prüfen und normalisieren
│   ├── planning/              # Reiserouten erstellen und anpassen (ohne Streamlit)
│   │   ├── inputs.py          #   Eingaben prüfen und bereinigen
│   │   ├── validation.py      #   Nur echte POIs, keine Duplikate, Tageszonen
│   │   ├── plans.py           #   Neue Route erstellen, gespeicherte reparieren
│   │   └── refinement.py      #   Route anpassen, ein Tag neu planen, Rückgängig
│   └── ui/                    # Streamlit-Oberfläche
│       ├── app.py             #   Hauptseite: Formular und Ablauf
│       ├── session.py         #   Session-State laden und speichern
│       ├── sidebar.py         #   Einstellungen
│       ├── history_view.py    #   Suchverlauf: laden, löschen, mitspeichern
│       ├── plan_view.py       #   Route, Feedback, Vergleich, Anpassen
│       ├── map_view.py        #   PyDeck-Karte
│       └── trace_view.py      #   Execution Trace
├── requirements.txt           # Festgelegte Abhängigkeiten (pip freeze)
├── .env.local                 # OPENAI_API_KEY (nicht weitergeben)
├── .streamlit/config.toml     # Streamlit-Einstellungen
├── data/                      # Gespeicherter Zustand, Feedback und Suchverlauf (wird angelegt)
├── CLAUDE.md                  # Hinweise für Claude Code
└── README.md
```

**Aufbau:**
- **Logik und Oberfläche sind getrennt:** Nur `trip_planner/ui/` greift auf `st.session_state` und Widgets zu. Die Logik-Module nutzen Streamlit nur für Caching (`@st.cache_data`).
- **Fortschritt per Callback:** `generate_plan` und `refine_plan` bekommen ihre Einstellungen als `AgentSettings` und einen `on_progress`-Callback übergeben. So lassen sie sich ohne Oberfläche testen.
- **Klassen nur dort, wo sie Zustand bündeln:**
  - `TravelAgent` führt den Agent-Loop aus.
  - `ToolState` sammelt, was die Tools während eines Laufs finden.
  - `FeedbackStore`, `AppStateStore` und `SearchHistoryStore` lesen und schreiben die Dateien.
  - Reiserouten bleiben JSON-artige dicts, weil sie direkt gespeichert und exportiert werden.

---

## Konfiguration im Code

Häufig angepasste Konstanten. Die meisten stehen in `trip_planner/config.py`, `INTEREST_TAGS`, `CHAIN_NAMES` und `KNOWN_ART_MUSEUMS` in `trip_planner/pois/tags.py`:

| Konstante | Zweck |
|---|---|
| `INTEREST_TAGS` | Welche OSM-Tags zu welchem Interesse gehören |
| `INTEREST_LABELS` | Anzeigenamen der Interessen |
| `PACE_OPTIONS` | Tempostufen und ihre Beschreibung für den Agenten |
| `CHAIN_NAMES` | Namen von Ketten, die ohne Marken-Tag aussortiert werden |
| `KNOWN_ART_MUSEUMS` | Kunstmuseen, die in OSM nicht als solche erkennbar sind (Name in Kleinbuchstaben) |
| `FEEDBACK_WEIGHTS` | Boost pro 👍 / 👎 |
| `MODEL_OPTIONS`, `DEFAULT_MODEL` | Modelle in der Seitenleiste |
| `FAST_MODE_MAX_STEPS`, `FAST_MODE_TOOL_BUDGET` | Grenzen im Fast Mode |
| `OPENAI_TIMEOUT_S`, `AGENT_TIMEOUT_S` | Zeitlimits |
| `MAX_DAYS`, `MAX_HISTORY` | Maximale Reisedauer und Anzahl gespeicherter Versionen |
| `HISTORY_DB_PATH`, `HISTORY_LIST_LIMIT` | Pfad der Suchverlauf-Datenbank und Anzahl der Einträge in der Seitenleiste |
| `OSM_USER_AGENT` | User-Agent für OSM-Dienste. **Bitte eine echte Kontaktadresse eintragen**, das verlangen die Nutzungsrichtlinien von Nominatim und Overpass. |

---

## Fehlerbehandlung

- **Externe Dienste** (Nominatim, Overpass, Wikivoyage): bis zu 3 Versuche mit exponentiellem Backoff. Bei HTTP 429 wird der `Retry-After`-Header beachtet. Andere 4xx-Fehler werden nicht wiederholt.
- **OpenAI:** Das SDK wiederholt Rate-Limits, Serverfehler und Timeouts selbst. Fehler werden in verständliche Hinweise übersetzt, z. B. „API Key ungültig“, „Guthaben aufgebraucht“, „Modell nicht gefunden“.
- **Unbekanntes Reiseziel:** wird vor dem Agenten erkannt, es entstehen keine OpenAI-Kosten.
- **Keine passenden Orte:** Der Agent bekommt einen Hinweis (größerer Radius, andere Interessen), und die Oberfläche zeigt Tipps.
- **Unlesbare Modellantworten:** JSON wird auch aus Codeblöcken oder Text herausgelöst. Klappt das nicht, siehst du eine Meldung und die rohe Antwort zum Aufklappen. Unvollständige oder abgelehnte Antworten werden erkannt.
- **Kaputte API-Antworten:** Fehlende Felder, falsche Typen und abgebrochene Overpass-Abfragen führen nicht zum Absturz.

---

## Fehlerbehebung

| Problem | Lösung |
|---|---|
| „Der OpenAI API Key fehlt“ | `.env.local` mit `OPENAI_API_KEY=…` anlegen und die App neu starten |
| „Das OpenAI-Modell wurde nicht gefunden“ | In der Seitenleiste ein Modell wählen, auf das dein Key Zugriff hat |
| „Overpass ist gerade nicht erreichbar“ / sehr lange POI-Suche | Die öffentlichen Overpass-Server sind zeitweise überlastet. Kurz warten und erneut versuchen, oder einen kleineren Ort wählen. |
| „Das Reiseziel … wurde nicht gefunden“ | Schreibweise prüfen und das Land ergänzen |
| Keine oder wenige Orte | Andere oder mehr Interessen wählen. Kleine Orte haben oft wenig OSM-Daten. |
| Änderungen an Filtern wirken nicht | POI-Suchen sind 30 Minuten gecacht: in der Seitenleiste **🧹 Cache leeren** |
| Agent bricht nach dem Zeitlimit ab | Fast Mode aktivieren, weniger Tage wählen oder das Zeitlimit erhöhen |

---

## Grenzen

- **Datenqualität:** Die Auswahl hängt von OpenStreetMap ab. Kleine Orte haben oft wenige getaggte Orte, und nicht alle Museen sind korrekt getaggt.
- **Overpass-Geschwindigkeit:** Die erste POI-Suche einer Stadt kann je nach Serverlast von wenigen Sekunden bis über eine Minute dauern. Wiederholte Suchen kommen aus dem Cache.
- **Ungleiche Zonen:** Die Tageszonen können unterschiedlich viele Orte enthalten.
- **Kosten:** Jeder Agenten-Lauf und jede Anpassung ruft die OpenAI API auf. Der Fast Mode reduziert die Zahl der Aufrufe.
- **Feedback:** Jeder Klick zählt. Es gibt keine Begrenzung auf eine Stimme pro Person.
- **Lokale Speicherung:** Alle Daten liegen nur lokal in `data/`. Es gibt keine Benutzerkonten. Im Suchverlauf gehören alle Einträge dem Nutzer `local`. Die Spalte `user_id` ist schon vorbereitet, damit sich später ein Login ergänzen lässt.

---

## Datenquellen und Lizenzen

- **Ortsdaten:** © [OpenStreetMap](https://www.openstreetmap.org/copyright)-Mitwirkende, Lizenz ODbL. Abgerufen über [Nominatim](https://nominatim.org/) und die [Overpass API](https://overpass-api.de/). Bitte deren Nutzungsrichtlinien beachten.
- **Reisetipps:** [Wikivoyage](https://de.wikivoyage.org/) (deutsch), Lizenz CC BY-SA. Die genutzten Artikel werden in der App als Quellen verlinkt.
- **Kartenkacheln:** © [CARTO](https://carto.com/attributions), Daten © OpenStreetMap-Mitwirkende.
- **KI:** [OpenAI API](https://platform.openai.com/)

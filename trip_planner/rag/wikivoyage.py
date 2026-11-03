"""RAG über Wikivoyage: Artikel laden, in Abschnitte teilen, per TF-IDF suchen."""

import html
import re
from html.parser import HTMLParser

import streamlit as st
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from trip_planner.config import WIKIVOYAGE_API_URL
from trip_planner.http_client import api_request, parse_json_response

# Wikivoyage-Artikel suchen und abrufen


def search_wikivoyage_article(destination):
    params = {
        "action": "query",
        "list": "search",
        "srsearch": destination,
        "srnamespace": 0,
        "srlimit": 1,
        "format": "json"
    }

    response = api_request(
        "GET",
        WIKIVOYAGE_API_URL,
        params=params,
        timeout=20,
        service="Wikivoyage"
    )

    data = parse_json_response(response, "Wikivoyage")

    # Unerwartete Struktur wie "kein Artikel" behandeln
    results = (data.get("query") or {}).get("search") if isinstance(data, dict) else None

    if not isinstance(results, list) or not results:
        return None

    return results[0].get("title") if isinstance(results[0], dict) else None


def fetch_wikivoyage_article(title):
    params = {
        "action": "query",
        "prop": "extracts",
        "titles": title,
        "explaintext": 0,
        "format": "json"
    }

    response = api_request(
        "GET",
        WIKIVOYAGE_API_URL,
        params=params,
        timeout=20,
        service="Wikivoyage"
    )

    data = parse_json_response(response, "Wikivoyage")

    pages = (data.get("query") or {}).get("pages") if isinstance(data, dict) else None

    if not isinstance(pages, dict) or not pages:
        return ""

    page = next(iter(pages.values()))
    extract = page.get("extract", "") if isinstance(page, dict) else ""

    return extract if isinstance(extract, str) else ""

# HTML entfernen und Text bereinigen


class HTMLTextExtractor(HTMLParser):

    BLOCK_TAGS = {
        "p", "div", "br", "h1", "h2", "h3",
        "h4", "h5", "h6", "li"
    }

    def __init__(self):
        super().__init__()
        self.text_parts = []

    def handle_starttag(self, tag, attrs):
        if tag in self.BLOCK_TAGS:
            self.text_parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.BLOCK_TAGS:
            self.text_parts.append("\n")

    def handle_data(self, data):
        self.text_parts.append(data)


def clean_html(raw_html):
    parser = HTMLTextExtractor()
    parser.feed(raw_html)
    parser.close()

    text = "".join(parser.text_parts)
    text = html.unescape(text)

    # Leerzeichen innerhalb der Zeilen normalisieren
    lines = [
        re.sub(r"\s+", " ", line).strip()
        for line in text.splitlines()
    ]

    # Leere Zeilen als Absatztrennung erhalten
    return "\n\n".join(
        line for line in lines if line
    )

# Text in Chunks aufteilen


def chunk_text(text, chunk_size=900):

    paragraphs = re.split(r"\n\s*\n", text)

    chunks = []
    current_chunk = ""

    def add_sentence(sentence):
        nonlocal current_chunk

        sentence = sentence.strip()

        if not sentence:
            return

        if len(sentence) > chunk_size:
            # Sehr lange Sätze an Wortgrenzen teilen
            words = sentence.split()

            for word in words:
                if len(current_chunk) + len(word) + 1 <= chunk_size:
                    current_chunk = (
                        current_chunk + " " + word
                    ).strip()
                else:
                    if current_chunk:
                        chunks.append(current_chunk)

                    current_chunk = word

            return

        if len(current_chunk) + len(sentence) + 1 <= chunk_size:
            current_chunk = (
                current_chunk + " " + sentence
            ).strip()
        else:
            if current_chunk:
                chunks.append(current_chunk)

            current_chunk = sentence

    for paragraph in paragraphs:

        sentences = re.split(
            r"(?<=[.!?])\s+",
            paragraph.strip()
        )

        for sentence in sentences:
            add_sentence(sentence)

    if current_chunk:
        chunks.append(current_chunk)

    return chunks

# TF-IDF-Index erstellen und cachen
# 24 Stunden Cache: Artikel ändern sich selten, und das Laden
# plus TF-IDF-Berechnung ist der teuerste Teil von RAG


@st.cache_data(ttl=86400, show_spinner=False)
def build_wikivoyage_index(destination): # RAG-Kette (build_wikivoyage_index → retrieve_wikivoyage_context)

    # Artikel suchen
    title = search_wikivoyage_article(destination)
    if not title:
        return None

    # Artikel herunterladen
    raw_html = fetch_wikivoyage_article(title)

    # HTML in Klartext umwandeln
    text = clean_html(raw_html)

    if not text:
        return None

    # Text aufteilen
    text_chunks = chunk_text(text, chunk_size=900)

    if not text_chunks:
        return None

    chunks = []

    for index, chunk in enumerate(text_chunks):
        chunks.append({
            "chunk_id": f"{title}_{index}",
            "source": f"https://de.wikivoyage.org/wiki/{title.replace(' ', '_')}",
            "text": chunk
        })

    # TF-IDF-Vektorisierung
    vectorizer = TfidfVectorizer(
        lowercase=True,
        ngram_range=(1, 2),
        max_features=10000
    )

    document_vectors = vectorizer.fit_transform(
        [chunk["text"] for chunk in chunks]
    )

    return {
        "title": title,
        "chunks":chunks,
        "vectorizer":vectorizer,
        "document_vectors":document_vectors
    }

# Semantische Suche implementieren


def retrieve_wikivoyage_context( # RAG-Kette (build_wikivoyage_index → retrieve_wikivoyage_context)
        destination,
        query,
        top_k=5
):

    # Vorhandenen Index laden oder erstellen
    index = build_wikivoyage_index(destination)

    if not index:
        return []

    vectorizer = index["vectorizer"]
    document_vectors = index["document_vectors"]
    chunks = index["chunks"]

    # Nutzeranfrage vektorisieren
    query_vector = vectorizer.transform([query])

    # Ähnlichkeit berechnen
    similarities = cosine_similarity(
        query_vector,
        document_vectors
    ).flatten()

    # Relevanteste Chunks ermitteln
    top_indices = similarities.argsort()[::-1][:top_k]

    results = []

    for index_position in top_indices:

        chunk = chunks[index_position]

        results.append({
            "chunk_id": chunk["chunk_id"],
            "source": chunk["source"],
            "text": chunk["text"],
            "score": float(similarities[index_position])
        })

    return results

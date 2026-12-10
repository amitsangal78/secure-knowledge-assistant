"""Search only the documents a team is allowed to read, then rerank."""

from __future__ import annotations

import re

from pgvector import Vector

from ska.auth import visible_teams
from ska.corpus import Document, Section
from ska.textutil import embed, embed_many, tokens

VECTOR_SEARCH_SQL = """
SELECT s.heading, s.chapter, s.body, s.slug, s.team, d.title, d.doc_id, d.version
FROM sections AS s
JOIN documents AS d ON d.doc_id = s.doc_id
WHERE s.team = ANY (%s)
ORDER BY s.embedding <=> %s
LIMIT %s
"""

QUANTITY = re.compile(
    r"\b\d[\d,]*\s*(days|day|usd|years|year|minutes|minute|hours|hour|characters)\b",
    re.IGNORECASE,
)
POINTER = re.compile(r"refer to the applicable", re.IGNORECASE)


def search(documents: list[Document], team: str, query: str) -> list[Section]:
    allowed = visible_teams(team)
    query_tokens = set(tokens(query))
    if not query_tokens:
        return []
    scored: list[tuple[int, Section]] = []
    for document in documents:
        if document.team not in allowed:
            continue
        for section in document.sections:
            overlap = len(query_tokens & set(tokens(f"{section.heading} {section.body}")))
            if overlap:
                scored.append((overlap, section))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [section for _, section in scored]


def vector_search(connection, team: str, query: str, limit: int = 20) -> list[dict]:
    """One SQL statement: team predicate and distance sort together."""
    rows = connection.execute(
        VECTOR_SEARCH_SQL,
        (list(visible_teams(team)), Vector(embed(query)), limit),
    ).fetchall()
    return [_row_hit(row) for row in rows]


def ranked_hits(documents: list[Document], team: str, query: str, limit: int = 80) -> list[dict]:
    """In-memory form of the SQL search: filter by team, sort by distance, then rerank."""
    allowed = visible_teams(team)
    chosen = [
        section
        for document in documents
        if document.team in allowed
        for section in document.sections
    ]
    vectors = embed_many([f"{section.heading}\n{section.body}" for section in chosen])
    query_vector = embed(query)
    scored = [(_cosine(query_vector, vector), section) for vector, section in zip(vectors, chosen)]
    scored.sort(key=lambda item: item[0], reverse=True)
    return rerank(query, [_section_hit(section) for _, section in scored[:limit]])


def rerank(query: str, hits: list[dict]) -> list[dict]:
    query_tokens = set(tokens(query))

    def score(hit: dict) -> int:
        heading = set(tokens(hit["section"]))
        body = set(tokens(hit["text"]))
        quantity = 5 if QUANTITY.search(hit["text"]) and QUANTITY.search(query) else 0
        pointer = -5 if POINTER.search(hit["text"]) and not QUANTITY.search(hit["text"]) else 0
        return 3 * len(query_tokens & heading) + len(query_tokens & body) + quantity + pointer

    return sorted(hits, key=score, reverse=True)


def citation(hit: dict) -> dict:
    return {
        "title": hit["title"],
        "doc_id": hit["doc_id"],
        "section": hit["section"],
        "chapter": hit["chapter"],
        "version": hit["version"],
    }


def _section_hit(section: Section) -> dict:
    return {
        "title": section.title,
        "doc_id": section.doc_id,
        "section": section.heading,
        "chapter": section.chapter,
        "version": section.version,
        "text": section.body,
        "team": section.team,
        "slug": section.slug,
        "section_number": section.section_number,
    }


def _row_hit(row) -> dict:
    heading, chapter, body, slug, team, title, doc_id, version = row
    return {
        "title": title,
        "doc_id": doc_id,
        "section": heading,
        "chapter": chapter,
        "version": version,
        "text": body,
        "team": team,
        "slug": slug,
        "section_number": None,
    }


def _cosine(left: list[float], right: list[float]) -> float:
    return sum(a * b for a, b in zip(left, right))

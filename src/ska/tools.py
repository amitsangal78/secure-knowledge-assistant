"""Knowledge tools. The team comes from the caller, never from a tool argument."""

from __future__ import annotations

import re
from dataclasses import dataclass

from ska.auth import visible_teams
from ska.corpus import Document
from ska.retrieve import ranked_hits
from ska.textutil import REFUSAL, tokens

NOT_FOUND = {"answer": REFUSAL, "results": []}

TOOL_ARGUMENTS = {
    "search_knowledge": ("query",),
    "get_document_section": ("doc_id", "section_id"),
    "list_sources": (),
}


@dataclass(frozen=True)
class ToolResult:
    status_code: int
    body: dict


class KnowledgeTools:
    def __init__(self, team: str, documents: list[Document]):
        self._team = team
        self._documents = documents

    def search_knowledge(self, query: str) -> ToolResult:
        query_tokens = set(tokens(query))
        hits = []
        for hit in ranked_hits(self._documents, self._team, query):
            if "does not publish" in hit["text"].lower():
                continue
            label = set(tokens(f"{hit['title']} {hit['section']}"))
            if query_tokens & label:
                hits.append(hit)
        if not hits:
            return ToolResult(200, dict(NOT_FOUND))
        return ToolResult(200, {"results": [_public_hit(hit) for hit in hits[:5]]})

    def get_document_section(self, doc_id: str, section_id: str) -> ToolResult:
        found = _find_section(self._documents, self._team, doc_id, section_id)
        if found is None:
            return ToolResult(200, dict(NOT_FOUND))
        return ToolResult(200, {"results": [_public_hit(found)]})

    def list_sources(self) -> ToolResult:
        allowed = visible_teams(self._team)
        sources = [
            {
                "title": document.title,
                "doc_id": document.doc_id,
                "team": document.team,
                "date": document.doc_date,
                "version": document.version,
            }
            for document in self._documents
            if document.team in allowed
        ]
        sources.sort(key=lambda source: source["doc_id"])
        return ToolResult(200, {"sources": sources})


def _find_section(documents: list[Document], team: str, doc_id: str, section_id: str) -> dict | None:
    allowed = visible_teams(team)
    wanted_doc = doc_id.strip().lower()
    wanted = section_id.strip().lower()
    for document in documents:
        names = {document.doc_id.lower(), document.title.lower()}
        if wanted_doc not in names or document.team not in allowed:
            continue
        for section in document.sections:
            names = {section.slug, section.heading.lower()}
            if section.section_number:
                names.add(section.section_number)
            if wanted in names:
                return {
                    "title": section.title,
                    "doc_id": section.doc_id,
                    "section": section.heading,
                    "chapter": section.chapter,
                    "version": section.version,
                    "text": section.body,
                    "team": section.team,
                }
    return None


def _public_hit(hit: dict) -> dict:
    text = hit["text"]
    snippet = text
    match = re.search(r"[^.]*\d[\d,]*[^.]*\.", text)
    if match:
        snippet = match.group(0).strip()
    return {
        "title": hit["title"],
        "doc_id": hit["doc_id"],
        "section": hit["section"],
        "chapter": hit["chapter"],
        "version": hit["version"],
        "text": snippet,
    }

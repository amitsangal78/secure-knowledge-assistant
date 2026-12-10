"""Parse the graded Markdown corpus. Latest version of each doc_id only."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import yaml

from ska.textutil import EMBEDDING_MODEL, section_number, slugify, strip_comments

FRONT_MATTER = ("title", "doc_id", "team", "date", "version")


@dataclass(frozen=True)
class Section:
    doc_id: str
    title: str
    team: str
    doc_date: str
    version: int
    heading: str
    chapter: str | None
    slug: str
    section_number: str | None
    body: str


@dataclass(frozen=True)
class Document:
    doc_id: str
    title: str
    team: str
    doc_date: str
    version: int
    content_hash: str
    sections: tuple[Section, ...]


def load_corpus(corpus_dir: Path) -> list[Document]:
    directory = corpus_dir.resolve()
    if directory.name != "documents" or directory.parent.name != "knowledge":
        raise ValueError(f"{directory} is not the graded corpus")
    if "documents-extra" in directory.parts or "docs" in directory.parts:
        raise ValueError(f"{directory} is not the graded corpus")
    parsed = [_parse(path) for path in sorted(directory.glob("*.md"))]
    chosen: dict[str, Document] = {}
    for doc in parsed:
        current = chosen.get(doc.doc_id)
        if current is None or (doc.version, doc.doc_date) > (current.version, current.doc_date):
            chosen[doc.doc_id] = doc
    return list(chosen.values())


def _parse(path: Path) -> Document:
    raw = path.read_text(encoding="utf-8")
    end = raw.find("\n---", 3)
    meta = yaml.safe_load(raw[3:end]) or {}
    body = strip_comments(raw[end + 4 :])
    sections = _sections(
        body,
        doc_id=str(meta["doc_id"]),
        title=str(meta["title"]),
        team=str(meta["team"]),
        doc_date=str(meta["date"]),
        version=int(meta["version"]),
    )
    stored = tuple(sections)
    payload = EMBEDDING_MODEL + "\n" + "\n".join(
        f"{section.heading}\n{section.body}" for section in stored
    )
    digest = hashlib.sha256(payload.encode()).hexdigest()
    return Document(
        doc_id=str(meta["doc_id"]),
        title=str(meta["title"]),
        team=str(meta["team"]),
        doc_date=str(meta["date"]),
        version=int(meta["version"]),
        content_hash=digest,
        sections=stored,
    )


def _sections(body: str, **common: object) -> list[Section]:
    chapters = _blocks(body, "## ")
    sections: list[Section] = []
    for heading, text in chapters:
        subsections = _blocks(text, "### ")
        if not subsections:
            if text.strip():
                sections.append(_section(heading, None, text, **common))
            continue
        for sub_heading, sub_text in subsections:
            if sub_text.strip():
                sections.append(_section(sub_heading, heading, sub_text, **common))
    return sections


def _blocks(text: str, marker: str) -> list[tuple[str, str]]:
    lines = text.splitlines()
    blocks: list[tuple[str, list[str]]] = []
    heading: str | None = None
    buffer: list[str] = []
    for line in lines:
        if line.startswith(marker) and not line.startswith(marker + "#"):
            if heading is not None:
                blocks.append((heading, buffer))
            heading = line[len(marker):].strip()
            buffer = []
        elif heading is not None:
            buffer.append(line)
    if heading is not None:
        blocks.append((heading, buffer))
    return [(name, "\n".join(chunk).strip()) for name, chunk in blocks]


def handbook_as_chapters(documents: list[Document]) -> list[Document]:
    """Replace the handbook's subsections with one chunk per chapter."""
    rewritten: list[Document] = []
    for document in documents:
        if document.doc_id != "all-employee-handbook":
            rewritten.append(document)
            continue
        grouped: dict[str, list[Section]] = {}
        order: list[str] = []
        for section in document.sections:
            name = section.chapter or section.heading
            if name not in grouped:
                order.append(name)
                grouped[name] = []
            grouped[name].append(section)
        chapters: list[Section] = []
        for name in order:
            parts = grouped[name]
            body = "\n\n".join(f"{part.heading}\n{part.body}" for part in parts)
            chapters.append(
                _section(
                    name,
                    None,
                    body,
                    doc_id=document.doc_id,
                    title=document.title,
                    team=document.team,
                    doc_date=document.doc_date,
                    version=document.version,
                )
            )
        rewritten.append(
            Document(
                doc_id=document.doc_id,
                title=document.title,
                team=document.team,
                doc_date=document.doc_date,
                version=document.version,
                content_hash=document.content_hash,
                sections=tuple(chapters),
            )
        )
    return rewritten


def _section(heading: str, chapter: str | None, body: str, **common: object) -> Section:
    return Section(
        heading=heading,
        chapter=chapter,
        slug=slugify(heading),
        section_number=section_number(heading),
        body=body.strip(),
        doc_id=str(common["doc_id"]),
        title=str(common["title"]),
        team=str(common["team"]),
        doc_date=str(common["doc_date"]),
        version=int(common["version"]),
    )

"""Create the pgvector schema and load the current documents."""

from __future__ import annotations

from collections.abc import Callable

import psycopg
from pgvector.psycopg import register_vector

from ska.auth import KEY_TABLE
from ska.corpus import Document
from ska.textutil import EMBED_DIM, embed

SCHEMA = f"""
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS documents (
    doc_id text PRIMARY KEY,
    title text NOT NULL,
    team text NOT NULL,
    doc_date text NOT NULL,
    version integer NOT NULL,
    content_hash text NOT NULL
);
CREATE TABLE IF NOT EXISTS sections (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    doc_id text NOT NULL REFERENCES documents(doc_id) ON DELETE CASCADE,
    team text NOT NULL,
    heading text NOT NULL,
    chapter text,
    slug text NOT NULL,
    section_number text,
    body text NOT NULL,
    embedding vector({EMBED_DIM}) NOT NULL,
    UNIQUE (doc_id, slug)
);
CREATE TABLE IF NOT EXISTS api_keys (
    key_hash text PRIMARY KEY,
    team text NOT NULL,
    status text NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_time timestamptz NOT NULL DEFAULT now(),
    team text,
    tool text NOT NULL,
    query text,
    outcome text NOT NULL
);
"""


def connect(database_url: str) -> psycopg.Connection:
    connection = psycopg.connect(database_url)
    connection.execute("CREATE EXTENSION IF NOT EXISTS vector")
    connection.commit()
    register_vector(connection)
    return connection


def ensure_schema(connection: psycopg.Connection) -> None:
    connection.execute(SCHEMA)
    for key_hash, (team, status) in KEY_TABLE.items():
        connection.execute(
            """
            INSERT INTO api_keys (key_hash, team, status)
            VALUES (%s, %s, %s)
            ON CONFLICT (key_hash) DO UPDATE
                SET team = EXCLUDED.team, status = EXCLUDED.status
            """,
            (key_hash, team, status),
        )
    connection.commit()


def sync_documents(
    connection: psycopg.Connection,
    documents: list[Document],
    embed_text: Callable[[str], list[float]] = embed,
) -> int:
    """Insert changed documents. Return how many documents were embedded."""
    embedded = 0
    keep = [document.doc_id for document in documents]
    for document in documents:
        row = connection.execute(
            "SELECT content_hash FROM documents WHERE doc_id = %s",
            (document.doc_id,),
        ).fetchone()
        if row is not None and row[0] == document.content_hash:
            continue
        embedded += 1
        connection.execute("DELETE FROM sections WHERE doc_id = %s", (document.doc_id,))
        connection.execute(
            """
            INSERT INTO documents (doc_id, title, team, doc_date, version, content_hash)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (doc_id) DO UPDATE SET
                title = EXCLUDED.title,
                team = EXCLUDED.team,
                doc_date = EXCLUDED.doc_date,
                version = EXCLUDED.version,
                content_hash = EXCLUDED.content_hash
            """,
            (
                document.doc_id,
                document.title,
                document.team,
                document.doc_date,
                document.version,
                document.content_hash,
            ),
        )
        for section in document.sections:
            vector = embed_text(f"{section.heading}\n{section.body}")
            connection.execute(
                """
                INSERT INTO sections
                    (doc_id, team, heading, chapter, slug, section_number, body, embedding)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    section.doc_id,
                    section.team,
                    section.heading,
                    section.chapter,
                    section.slug,
                    section.section_number,
                    section.body,
                    vector,
                ),
            )
    connection.execute(
        "DELETE FROM documents WHERE NOT (doc_id = ANY(%s))",
        (keep,),
    )
    connection.commit()
    return embedded

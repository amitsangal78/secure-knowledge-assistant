import os
from pathlib import Path

import pytest

from ska.corpus import load_corpus
from ska.index import connect, ensure_schema, sync_documents
from ska.textutil import EMBED_DIM, embed

CORPUS = Path(__file__).resolve().parents[2] / "data" / "knowledge" / "documents"
DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://ska:change-me@127.0.0.1:5433/secure_knowledge",
)


@pytest.fixture(scope="module")
def connection():
    try:
        conn = connect(DATABASE_URL)
    except Exception as exc:
        pytest.skip(f"Postgres is not available: {exc}")
    ensure_schema(conn)
    yield conn
    conn.close()


def test_schema_extension_and_tables(connection):
    extension = connection.execute(
        "SELECT extname FROM pg_extension WHERE extname = 'vector'"
    ).fetchone()
    tables = {
        row[0]
        for row in connection.execute(
            """
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'public'
              AND table_name IN ('documents', 'sections', 'api_keys', 'audit_events')
            """
        )
    }
    stored_keys = connection.execute("SELECT key_hash FROM api_keys").fetchall()
    assert extension is not None
    assert tables == {"documents", "sections", "api_keys", "audit_events"}
    assert len(stored_keys) == 4
    assert all(len(row[0]) == 64 and row[0] not in {"hr_key", "finance_key", "general_key", "revoked_key"} for row in stored_keys)


def test_load_skips_unchanged_documents(connection):
    connection.execute("TRUNCATE documents CASCADE")
    connection.commit()
    documents = load_corpus(CORPUS)
    calls = {"count": 0}

    def counting_embed(text: str) -> list[float]:
        calls["count"] += 1
        return embed(text)

    first = sync_documents(connection, documents, counting_embed)
    embedded_once = calls["count"]
    second = sync_documents(connection, documents, counting_embed)
    assert first == 11
    assert second == 0
    assert calls["count"] == embedded_once
    titles = {
        row[0]
        for row in connection.execute("SELECT title FROM documents")
    }
    assert len(titles) == 11
    assert "Leave Policy v1" not in titles
    missing = connection.execute(
        "SELECT count(*) FROM sections WHERE embedding IS NULL"
    ).fetchone()[0]
    width = connection.execute(
        "SELECT vector_dims(embedding) FROM sections LIMIT 1"
    ).fetchone()[0]
    assert missing == 0
    assert width == EMBED_DIM

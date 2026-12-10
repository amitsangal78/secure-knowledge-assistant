import os

import pytest
from fastapi.testclient import TestClient

from ska.api import create_app
from ska.corpus import load_corpus
from ska.index import connect, ensure_schema
from pathlib import Path

CORPUS = Path(__file__).resolve().parents[2] / "data" / "knowledge" / "documents"
DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://ska:change-me@127.0.0.1:5433/secure_knowledge",
)


@pytest.fixture()
def connection():
    try:
        conn = connect(DATABASE_URL)
    except Exception as exc:
        pytest.skip(f"Postgres is not available: {exc}")
    ensure_schema(conn)
    yield conn
    conn.close()


def test_external_calls_write_one_row_and_hide_restricted_text(connection):
    documents = load_corpus(CORPUS)
    app = TestClient(create_app(documents=documents, connection=connection))
    before = connection.execute("SELECT count(*) FROM audit_events").fetchone()[0]
    asked = app.post(
        "/ask",
        json={"question": "What is the company's policy on pets in the office?"},
        headers={"X-API-Key": "general_key"},
    )
    assert asked.status_code == 200
    after_ask = connection.execute("SELECT count(*) FROM audit_events").fetchone()[0]
    assert after_ask == before + 1
    fetched = app.post(
        "/tools/get_document_section",
        json={"doc_id": "hr-salary-bands", "section_id": "band-structure"},
        headers={"X-API-Key": "finance_key"},
    )
    assert fetched.status_code == 200
    row = connection.execute(
        """
        SELECT event_time, team, tool, query, outcome
        FROM audit_events ORDER BY id DESC LIMIT 1
        """
    ).fetchone()
    stored = " ".join("" if value is None else str(value) for value in row)
    assert row[0] is not None
    assert row[1:] == ("finance", "get_document_section", None, "not_found")
    assert "finance_key" not in stored
    assert "hr-salary-bands" not in stored
    assert "90,000" not in stored
    assert "Band C" not in stored

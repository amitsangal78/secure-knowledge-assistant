import os

import pytest

from ska.index import connect, ensure_schema
from ska.retrieve import rerank, vector_search
from ska.textutil import embed

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://ska:change-me@127.0.0.1:5433/secure_knowledge",
)
QUESTION = "How many days of annual leave do employees get?"


@pytest.fixture(scope="module")
def connection():
    try:
        conn = connect(DATABASE_URL)
    except Exception as exc:
        pytest.skip(f"Postgres is not available: {exc}")
    ensure_schema(conn)
    rows = conn.execute("SELECT id, heading, body FROM sections").fetchall()
    if not rows:
        pytest.skip("The section index is empty")
    for section_id, heading, body in rows:
        conn.execute(
            "UPDATE sections SET embedding = %s WHERE id = %s",
            (embed(f"{heading}\n{body}"), section_id),
        )
    conn.commit()
    yield conn
    conn.close()


def test_finance_vector_search_excludes_hr(connection):
    hits = vector_search(connection, "finance", "salary bands")
    assert all(hit["team"] != "hr" for hit in hits)
    assert all(hit["doc_id"] != "hr-salary-bands" for hit in hits)
    assert all(hit["title"] != "Salary Bands" for hit in hits)


def test_database_top_hit_is_annual_leave(connection):
    hits = rerank(QUESTION, vector_search(connection, "hr", QUESTION))
    top = hits[0]
    assert top["title"] == "Leave Policy"
    assert top["section"] == "Annual Leave"
    assert "24 days" in top["text"]

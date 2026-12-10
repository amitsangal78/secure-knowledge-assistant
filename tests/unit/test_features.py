from pathlib import Path

from fastapi.testclient import TestClient

from ska.api import create_app
from ska.auth import KEY_TABLE, authenticate, hash_key
from ska.corpus import load_corpus
from ska.retrieve import search
from ska.textutil import EMBED_DIM

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "data" / "knowledge" / "documents"
GRADED_HEADINGS = (
    "Annual Leave",
    "Band Structure",
    "Investigation",
    "Devices",
    "Meal Allowance",
    "Approval Limits",
    "Vendor Quotes",
    "Record Retention",
    "Air Travel",
    "Response Times",
    "Office Hours",
    "Conflicts of Interest",
    "Passwords and Access",
    "Company Holidays",
)


def test_graded_headings_are_parsed():
    files = list(CORPUS.glob("*.md"))
    assert len(files) == 12
    headings = {section.heading for doc in load_corpus(CORPUS) for section in doc.sections}
    assert set(GRADED_HEADINGS) <= headings


def test_loader_refuses_other_folders():
    extra = ROOT / "data" / "knowledge" / "documents-extra"
    docs = ROOT / "docs"
    for path in (extra, docs):
        try:
            load_corpus(path)
        except ValueError:
            continue
        raise AssertionError(path)


def test_seed_keys_are_stored_as_hashes():
    expected = {
        "hr_key": "hr",
        "finance_key": "finance",
        "general_key": "general",
    }
    for raw, team in expected.items():
        identity = authenticate(raw)
        assert identity is not None
        assert identity.team == team
        assert hash_key(raw) in KEY_TABLE
        assert raw not in KEY_TABLE
    assert authenticate("revoked_key") is None
    assert all(len(key) == 64 and key != "hr_key" for key in KEY_TABLE)


def test_bad_keys_are_rejected_before_sections_are_read():
    calls = {"count": 0}

    def read_sections() -> None:
        calls["count"] += 1

    client = TestClient(create_app(read_sections))
    bodies = []
    for headers in ({}, {"X-API-Key": "not-a-key"}, {"X-API-Key": "revoked_key"}):
        response = client.post("/ask", json={"question": "salary bands"}, headers=headers)
        bodies.append((response.status_code, response.json()))
    assert bodies == [(401, {"detail": "Unauthorized"})] * 3
    assert calls["count"] == 0


def test_finance_search_hides_salary_bands():
    documents = load_corpus(CORPUS)
    hits = search(documents, "finance", "salary bands")
    blob = " ".join(f"{hit.title} {hit.doc_id} {hit.body}" for hit in hits)
    assert "Salary Bands" not in blob
    assert "hr-salary-bands" not in blob
    assert "90,000" not in blob

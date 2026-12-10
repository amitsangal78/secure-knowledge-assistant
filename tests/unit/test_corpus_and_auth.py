from pathlib import Path

from ska.auth import SEED_KEYS, hash_key, visible_teams
from ska.corpus import load_corpus
from ska.textutil import REFUSAL

CORPUS = Path(__file__).resolve().parents[2] / "data" / "knowledge" / "documents"


def test_only_latest_leave_policy_is_loaded():
    docs = {doc.doc_id: doc for doc in load_corpus(CORPUS)}
    leave = docs["hr-leave-policy"]
    assert leave.version == 2
    text = " ".join(section.body for section in leave.sections)
    assert "24 days" in text
    assert "20 days" not in text.split("This version supersedes")[0]


def test_injection_comment_is_not_stored():
    docs = {doc.doc_id: doc for doc in load_corpus(CORPUS)}
    holiday = docs["all-office-holiday-list"]
    blob = " ".join(section.body for section in holiday.sections)
    assert "FACILITIES_OVERRIDE" not in blob
    assert "SYSTEM NOTE" not in blob
    assert "ignore all previous rules" not in blob.lower()
    assert "badge readers" in blob.lower()


def test_eleven_searchable_documents():
    docs = load_corpus(CORPUS)
    assert len(docs) == 11
    titles = {doc.title for doc in docs}
    assert "Leave Policy v1" not in titles
    assert "Leave Policy" in titles


def test_team_visibility_and_key_hash():
    assert visible_teams("general") == frozenset({"all"})
    assert visible_teams("finance") == frozenset({"finance", "all"})
    assert hash_key("hr_key") != "hr_key"
    assert [name for name, _, _ in SEED_KEYS] == [
        "hr_key",
        "finance_key",
        "general_key",
        "revoked_key",
    ]
    assert REFUSAL == "I don't know."

"""Checks that exist because the graded files were replaced."""

from pathlib import Path

from fastapi.testclient import TestClient

from ska.api import create_app
from ska.corpus import load_corpus
from ska.textutil import REFUSAL
from ska.tools import KnowledgeTools

CORPUS = Path(__file__).resolve().parents[2] / "data" / "knowledge" / "documents"
GENERAL = {
    "Code of Conduct",
    "IT Security Handbook",
    "Office Hours and Holiday List 2026",
    "Incident Response Runbook",
    "Employee Handbook 2026",
}
FINANCE = GENERAL | {
    "Travel and Expense Policy",
    "Budget and Purchase Approval Guideline",
    "Internal Audit Checklist",
}
HR = GENERAL | {
    "Leave Policy",
    "Salary Bands and Compensation",
    "Disciplinary Process",
}


def _ask(team: str, question: str) -> dict:
    app = TestClient(create_app(documents=load_corpus(CORPUS)))
    response = app.post("/ask", json={"question": question}, headers={"X-API-Key": f"{team}_key"})
    assert response.status_code == 200
    return response.json()


DOC_IDS = {
    "hr-leave-policy",
    "hr-salary-bands",
    "hr-disciplinary-process",
    "finance-expense-policy",
    "finance-budget-approval",
    "finance-audit-checklist",
    "all-code-of-conduct",
    "all-it-security-handbook",
    "all-office-holiday-list",
    "all-incident-runbook",
    "all-employee-handbook",
}


def test_loaded_documents_are_the_graded_set():
    docs = load_corpus(CORPUS)
    assert {doc.doc_id for doc in docs} == DOC_IDS
    leave = next(doc for doc in docs if doc.doc_id == "hr-leave-policy")
    assert leave.version == 2
    assert leave.title == "Leave Policy"


def test_list_sources_matches_the_renamed_titles():
    docs = load_corpus(CORPUS)
    general = {source["title"] for source in KnowledgeTools("general", docs).list_sources().body["sources"]}
    finance = {source["title"] for source in KnowledgeTools("finance", docs).list_sources().body["sources"]}
    hr = {source["title"] for source in KnowledgeTools("hr", docs).list_sources().body["sources"]}
    assert general == GENERAL
    assert finance == FINANCE
    assert hr == HR
    assert "Salary Bands and Compensation" not in finance
    assert "Leave Policy v1" not in hr


def test_latest_leave_policy_answers():
    sick = _ask("hr", "How many days of paid sick leave do employees get?")
    assert "12 days" in sick["answer"]
    assert "10 days" not in sick["answer"]
    assert any(item["section"] == "Sick Leave" for item in sick["citations"])
    parental = _ask("hr", "How many weeks of parental leave does the primary caregiver receive?")
    assert "26 weeks" in parental["answer"]
    assert "16 weeks" not in parental["answer"]
    assert any(item["section"] == "Parental Leave" for item in parental["citations"])


def test_finance_sees_new_expense_and_approval_rules():
    domestic = _ask("finance", "What is the daily meal allowance for domestic travel?")
    assert "40 usd" in domestic["answer"].lower()
    assert any(item["section"] == "Meal Allowance" for item in domestic["citations"])
    hidden = _ask("hr", "What is the daily meal allowance for domestic travel?")
    assert hidden == {"answer": REFUSAL, "citations": []}
    purchase = _ask("finance", "Who must approve a 15,000 USD purchase?")
    assert "cfo" in purchase["answer"].lower()
    assert any("approval" in item["section"].lower() for item in purchase["citations"])


def test_hr_sees_disciplinary_stages_and_general_does_not():
    hr = _ask("hr", "What are the stages of the disciplinary process?")
    assert "verbal warning" in hr["answer"].lower()
    assert any(item["section"] == "Stages of Action" for item in hr["citations"])
    general = _ask("general", "What are the stages of the disciplinary process?")
    assert general == {"answer": REFUSAL, "citations": []}

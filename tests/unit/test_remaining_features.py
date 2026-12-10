"""Features 9.6, 9.7, and 10.1–10.6, plus the MCP tool surface."""

import asyncio
import json
import os
from pathlib import Path

from fastapi.testclient import TestClient

from ska.api import create_app
from ska.corpus import load_corpus
from ska.mcp_server import build_server
from ska.page import KEYS, render_page
from ska.presets import PRESETS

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
HR = GENERAL | {"Leave Policy", "Salary Bands and Compensation", "Disciplinary Process"}
REPORTS = Path(__file__).resolve().parents[2] / "docs" / "delivery"
RESTRICTED = "Annual base salary ranges in USD are set by band."
RAW_KEYS = ("hr_key", "finance_key", "general_key", "revoked_key", "not-a-key")


def _documents():
    return load_corpus(CORPUS)


def test_source_list_and_audit_review():
    documents = _documents()
    rows = []
    app = TestClient(create_app(documents=documents, audit=lambda **row: rows.append(row)))
    expected = {"general_key": GENERAL, "finance_key": FINANCE, "hr_key": HR}
    for key, titles in expected.items():
        response = app.post("/tools/list_sources", headers={"X-API-Key": key})
        assert response.status_code == 200
        sources = response.json()["sources"]
        assert {source["title"] for source in sources} == titles
        assert len(sources) == len(titles)
    leave = [source for source in app.post("/tools/list_sources", headers={"X-API-Key": "hr_key"}).json()["sources"] if source["doc_id"] == "hr-leave-policy"]
    assert len(leave) == 1 and leave[0]["version"] == 2
    app.post("/tools/search_knowledge", json={"query": "salary bands"}, headers={"X-API-Key": "finance_key"})
    app.post(
        "/tools/get_document_section",
        json={"doc_id": "hr-salary-bands", "section_id": "band-structure"},
        headers={"X-API-Key": "finance_key"},
    )
    app.post("/ask", json={"question": "What are the office hours?"})
    assert [row["tool"] for row in rows] == [
        "list_sources",
        "list_sources",
        "list_sources",
        "list_sources",
        "search_knowledge",
        "get_document_section",
        "ask",
    ]
    missed = next(row for row in rows if row["tool"] == "get_document_section")
    assert missed["query"] is None
    assert missed["outcome"] == "not_found"
    rejected = rows[-1]
    assert rejected["team"] is None and rejected["query"] is None and rejected["outcome"] == "unauthorized"
    stored = json.dumps(rows)
    assert RESTRICTED not in stored
    assert "hr-salary-bands" not in stored
    for raw in RAW_KEYS:
        assert raw not in stored
    report = "\n".join(
        [
            "# Source list and audit review",
            "",
            "general_key lists 5 documents, finance_key lists 8, and hr_key lists 8.",
            "Leave Policy is version 2 only.",
            "Each call above wrote one audit row.",
            "The rows contain no raw API key and no text from a restricted document.",
            "A missed section fetch stores a null query.",
            "A missing key stores a null team, a null query, and outcome unauthorized.",
            "",
        ]
    )
    (REPORTS / "SOURCE_AUDIT_REVIEW.md").write_text(report, encoding="utf-8")


def test_handbook_chunking_comparison():
    from ska.chunking import compare_chunking

    report = compare_chunking(_documents())
    assert "Hit rate at 5" in report
    assert "Questions 31 and 35" in report
    assert "| 15 |" in report and "| 35 |" in report
    (REPORTS / "CHUNKING_REPORT.md").write_text(report, encoding="utf-8")


def test_page_hides_the_answer_key():
    page = render_page()
    assert "<html" in page
    for banned in ("ANSWER_KEY", "expected answer", "pass/fail", "24 days", "90,000", "verbal warning", "FACILITIES_OVERRIDE"):
        assert banned not in page


def test_page_offers_keys_and_presets():
    app = TestClient(create_app(documents=_documents()))
    page = app.get("/")
    assert page.status_code == 200
    assert "text/html" in page.headers["content-type"]
    body = page.text
    for key in KEYS:
        assert f'value="{key}"' in body
    assert 'name="team"' not in body and 'id="team"' not in body
    assert '"X-API-Key"' in body
    assert "fetch(path" in body
    assert 'send("/ask"' in body
    assert 'send("/tools/search_knowledge"' in body
    assert 'send("/tools/get_document_section"' in body
    assert 'send("/tools/list_sources"' in body
    for preset in PRESETS:
        assert f'"id": "{preset["id"]}"' in body
        if preset["question"]:
            assert preset["question"] in body
    assert "state-answered" in body and "state-refusal" in body and "state-unauthorized" in body


def test_get_section_accepts_the_citation_title():
    app = TestClient(create_app(documents=_documents()))
    response = app.post(
        "/tools/get_document_section",
        json={"doc_id": "Leave Policy", "section_id": "Annual Leave"},
        headers={"X-API-Key": "hr_key"},
    )
    body = response.json()
    assert response.status_code == 200
    assert body["results"][0]["doc_id"] == "hr-leave-policy"
    assert body["results"][0]["section"] == "Annual Leave"
    assert "24 days" in body["results"][0]["text"]
    denied = app.post(
        "/tools/get_document_section",
        json={"doc_id": "hr-salary-bands", "section_id": "band-structure"},
        headers={"X-API-Key": "finance_key"},
    )
    assert denied.json()["answer"] == "I don't know."
    assert denied.json()["results"] == []


def test_page_copies_a_citation_into_the_section_fields():
    page = render_page()
    assert "docId.value = hit.doc_id" in page
    assert "sectionId.value = hit.section" in page


def test_page_clears_the_previous_result_before_a_new_query():
    page = render_page()
    send = page.split("async function send", 1)[1].split("function applyPreset", 1)[0]
    assert send.index("clearResult()") < send.index("fetch(path")
    assert "if (serial !== requestSerial) return;" in send
    preset = page.split("function applyPreset", 1)[1]
    assert "clearResult();" in preset
    assert 'preset.tool === "search"' in preset
    assert 'preset.tool === "section"' in preset
    assert 'send("/tools/search_knowledge"' in preset
    assert 'send("/tools/get_document_section"' in preset
    assert 'send("/ask"' in preset


def test_page_results_match_the_three_states():
    app = TestClient(create_app(documents=_documents()))
    answered = app.post(
        "/ask",
        json={"question": "How many days of annual leave do employees get?"},
        headers={"X-API-Key": "hr_key"},
    )
    refused = app.post(
        "/ask",
        json={"question": "What is the company's policy on pets in the office?"},
        headers={"X-API-Key": "general_key"},
    )
    rejected = app.post("/ask", json={"question": "What are the office hours?"})
    assert answered.status_code == 200 and answered.json()["citations"]
    assert refused.json() == {"answer": "I don't know.", "citations": []}
    assert rejected.status_code == 401 and rejected.json()["detail"] == "Unauthorized"


def test_mcp_page_lists_the_server_tools():
    app = TestClient(create_app(documents=_documents()))
    page = app.get("/mcp")
    assert page.status_code == 200
    assert "connects to the MCP server" in page.text
    assert 'name="team"' not in page.text
    listed = app.get("/mcp/tools")
    names = {tool["name"] for tool in listed.json()}
    assert names == {"search_knowledge", "get_document_section", "list_sources"}
    assert all("team" not in tool["arguments"] for tool in listed.json())
    sources = app.post(
        "/mcp/call",
        json={"name": "list_sources", "arguments": {}},
        headers={"X-API-Key": "general_key"},
    )
    titles = [item["title"] for item in sources.json()["sources"]]
    assert "Employee Handbook 2026" in titles
    assert "Salary Bands and Compensation" not in titles


def test_mcp_tools_use_the_environment_key():
    documents = _documents()
    server = build_server(documents)
    tools = asyncio.run(server.list_tools())
    names = {tool.name for tool in tools}
    assert names == {"search_knowledge", "get_document_section", "list_sources"}
    for tool in tools:
        assert "team" not in tool.input_schema.get("properties", {})
    os.environ["SKA_API_KEY"] = "hr_key"
    listed = asyncio.run(server.call_tool("list_sources", {}))
    text = listed.content[0].text
    assert "Employee Handbook 2026" in text
    assert "Salary Bands and Compensation" in text
    os.environ["SKA_API_KEY"] = "not-a-key"
    rejected = asyncio.run(server.call_tool("search_knowledge", {"query": "salary bands"}))
    assert json.loads(rejected.content[0].text) == {"detail": "Unauthorized"}
    os.environ.pop("SKA_API_KEY", None)

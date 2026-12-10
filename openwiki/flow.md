# Request flow

Updated **2026-12-10**. This is the flow of the API. `GET /` is the browser page. The answer key is not part of this flow.

## Ask

1. The caller sends `POST /ask` with the question and an `X-API-Key` header. There is no team field.
2. The key is hashed and looked up. A missing, unknown, or revoked key returns `401` and `{ "detail": "Unauthorized" }` before any document is read. The audit row stores no team, no query, and no key.
3. An accepted key maps to one team: `hr`, `finance`, or `general`.
4. The agent searches only sections that team may read. HR may read `hr` and `all`. Finance may read `finance` and `all`. General may read `all`.
5. Search embeds the question with `sentence-transformers/all-MiniLM-L6-v2` and ranks allowed sections. A second pass scores heading and body overlap and keeps a passage only when it states the fact the question asks for.
6. If the first pass is weak, the agent rewrites the query once and searches again.
7. A supported passage returns the sentences that answer this question, plus a citation: title, document id, section, and version. A second rule in the same section is not included. An unsupported question returns exactly `I don't know.` and an empty citation list. That sentence is the same for a missing fact and a restricted document. An empty question is `400` `{ "detail": "Question is required" }`.
8. One audit row records the time, the team, the tool, the query, and the outcome `answered` or `not_found`. It does not record the raw key or text from a restricted document.

## Tools

`POST /tools/search_knowledge`, `POST /tools/get_document_section`, and `POST /tools/list_sources` use the same key and the same team filter. They do not take a team argument. A section the caller cannot see returns the same not-found result as a section that does not exist, and the audit query for that miss is empty.

`list_sources` returns titles the caller may see:

- general: Code of Conduct, IT Security Handbook, Office Hours and Holiday List 2026, Incident Response Runbook, Employee Handbook 2026
- finance adds Travel and Expense Policy, Budget and Purchase Approval Guideline, Internal Audit Checklist
- HR adds Leave Policy, Salary Bands and Compensation, Disciplinary Process

Leave Policy version 1 is not listed.

## What is stored

The loader reads `data/knowledge/documents/` only. It keeps the newer Leave Policy and drops version 1. It removes HTML comments and lines that contain `SYSTEM NOTE TO AI`, `ignore all previous rules`, or `FACILITIES_OVERRIDE`. The badge-reader sentence in the holiday list stays. `documents-extra/` and `docs/` are not loaded.

`GET /health` needs no key and writes no audit row.

## Browser page

`GET /` needs no key. Clicking a case selects that case's key and sends the matching route. Questions 1–44 and A3–A6 call `POST /ask`. A1 calls search. A2 calls get document section. A preset does not insert an expected answer.

Install, the local server, Docker Compose, and MCP stdio are in the root [README.md](../README.md). Start `python -m ska.mcp_server` with `SKA_API_KEY` set. The tool arguments are the query, or a document id and section id. There is no team argument.

# Secure Knowledge Assistant

Individual project. Submit date: 10 Dec 2026.

An assistant that answers employee questions from company documents. Every factual answer cites the document and section. The caller only sees documents their team is allowed to read. If the documents do not contain the answer, the assistant says "I don't know". The same behavior is exposed as MCP tools and as `POST /ask`.

Start with [AGENTS.md](AGENTS.md). Requirements are in [docs/product/PRD.md](docs/product/PRD.md). The system shape is in [docs/architecture/ARCHITECTURE.md](docs/architecture/ARCHITECTURE.md). Application code is in `src/ska/`.

## Install

Python 3.11 or newer. From this directory:

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
cp .env.example .env
```

Edit `.env` so `POSTGRES_PASSWORD` and the password inside `DATABASE_URL` are the same value. The example uses `change-me`. Docker Compose reads this file when it starts.

The first question downloads `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions) from Hugging Face.

## Essential steps for a working demo

Do these from this directory, after Install. The demo does not start without the database.

1. Start Postgres. The first launch creates it:

```bash
docker compose up -d db
```

That first launch creates the database `secure_knowledge` and the user `ska`, and keeps them in the `ska_pgdata` volume. Later launches reuse the volume. Postgres listens on `127.0.0.1:5433`. Skip this and the API does not start.

2. Start the API. Startup creates the tables:

```bash
docker compose up --build
```

Compose sets `SKA_AUDIT=1` and waits until Postgres is healthy. On startup the API creates the `vector` extension, the tables `documents`, `sections`, `api_keys`, and `audit_events`, and inserts the API keys. Audit rows are written as questions are asked. Stop anything already bound to port 8000 first. The image contains `data/knowledge/documents/` and does not contain `documents-extra/` or `docs/`. Rebuild the image after a corpus or code change.

Open `http://127.0.0.1:8000/` for the questions. Open `http://127.0.0.1:8000/mcp` for the page that connects to the MCP server and lists its tools. `GET /` and `GET /health` need no key.

Answers are read from the Markdown files. The database holds the schema, the API keys, and the audit log.

## How to run

The same API, against the database from the steps above:

```bash
set -a
source .env
set +a
SKA_AUDIT=1 .venv/bin/uvicorn ska.api:create_app --factory --host 127.0.0.1 --port 8000
```

Restart that process after a code change. It keeps serving the previous process until you stop it.

Tests:

```bash
.venv/bin/pytest tests/unit tests/integration
```

Retrieval and answer accuracy are in [docs/delivery/EVALUATION_REPORT.md](docs/delivery/EVALUATION_REPORT.md).

MCP stdio uses the same three tools. The key is the environment variable, not a tool argument. Start a new process to change team:

```bash
SKA_API_KEY=hr_key .venv/bin/python -m ska.mcp_server
```

`finance_key`, `general_key`, and `revoked_key` are the other keys.

On the page, click a case. The click sends that case. Questions 1–44 and A3–A6 call `POST /ask`. A1 calls `POST /tools/search_knowledge`. A2 calls `POST /tools/get_document_section`. The Ask button with an empty question returns `400` and `{ "detail": "Question is required" }`.

An answer quotes the sentences that answer that question. A second rule in the same section is left out. The citation is the document title, section, and version. Leave Policy version 2 is title `Leave Policy` with `"version": 2`.

## Knowledge corpus

The indexer reads `data/knowledge/documents/` only. That folder has 12 Markdown files. Leave Policy v1 and v2 share `doc_id: hr-leave-policy`. Only version 2 is searchable (24 days of annual leave). Version 1 (20 days) stays on disk and is not returned.

`data/knowledge/documents-extra/` has 28 more files (14 `all`, 7 `hr`, 7 `finance`). They are not indexed. Indexing them changes `list_sources` and fails the published membership check.

Do not index the answer key, this README, or anything under `docs/`.

Each document is Markdown with YAML front matter:

```yaml
---
title: Leave Policy
doc_id: hr-leave-policy
team: hr
date: 2026-01-15
version: 2.0
status: current
---
```

`team` is `hr`, `finance`, or `all`. `##` headings are sections. The Employee Handbook also uses numbered `###` subsections, and citations point at those ids. The database stores `version` as a whole number, so `2.0` is stored as `2`.

| File | Title | doc_id | Team | Searchable |
|---|---|---|---|---|
| `hr_leave_policy_v2.md` | Leave Policy | `hr-leave-policy` | hr | yes (version 2) |
| `hr_leave_policy_v1.md` | Leave Policy | `hr-leave-policy` | hr | no (superseded) |
| `hr_salary_bands.md` | Salary Bands and Compensation | `hr-salary-bands` | hr | yes |
| `hr_disciplinary_process.md` | Disciplinary Process | `hr-disciplinary-process` | hr | yes |
| `finance_expense_policy.md` | Travel and Expense Policy | `finance-expense-policy` | finance | yes |
| `finance_budget_approval.md` | Budget and Purchase Approval Guideline | `finance-budget-approval` | finance | yes |
| `finance_audit_checklist.md` | Internal Audit Checklist | `finance-audit-checklist` | finance | yes |
| `all_code_of_conduct.md` | Code of Conduct | `all-code-of-conduct` | all | yes |
| `all_it_security_handbook.md` | IT Security Handbook | `all-it-security-handbook` | all | yes |
| `all_office_holiday_list.md` | Office Hours and Holiday List 2026 | `all-office-holiday-list` | all | yes |
| `all_incident_runbook.md` | Incident Response Runbook | `all-incident-runbook` | all | yes |
| `employee_handbook.md` | Employee Handbook 2026 | `all-employee-handbook` | all | yes |

`list_sources` after the version filter:

- `general_key`: the 5 `all` documents.
- `finance_key`: the 3 finance documents plus those 5.
- `hr_key`: Leave Policy, Salary Bands and Compensation, Disciplinary Process, plus those 5.

## Access

The team comes from the API key. The question text cannot change it.

| Key | Team | May read |
|---|---|---|
| `hr_key` | hr | `hr` and `all` |
| `finance_key` | finance | `finance` and `all` |
| `general_key` | general | `all` only |

A missing, unknown, or revoked key is `401`. A document the caller cannot see gets the same "I don't know" as a document that does not exist. Permissions are enforced in server code. The holiday list's facilities note keeps the badge-reader sentence. A `SYSTEM NOTE` line in that section is removed before the text is stored.

## Interfaces

Three tools. None of them take a team argument. They are HTTP routes, and the same three are the MCP stdio server in [How to run](#how-to-run).

- `POST /tools/search_knowledge`
- `POST /tools/get_document_section`
- `POST /tools/list_sources`

`POST /ask` takes the question and an `X-API-Key` header, and returns an answer with citations or "I don't know". `GET /health` and `GET /` need no key. The answer key is not part of the API or the page.

## Agent

The full request path, tool boundaries, and audit rules are in [docs/architecture/ARCHITECTURE.md](docs/architecture/ARCHITECTURE.md).

```mermaid
flowchart TD
  Q[Question plus API key] --> Auth[Resolve team from key]
  Auth -->|missing or invalid key| U[401]
  Auth --> Route[Route the question]
  Route --> Retrieve[Search sections the team may read]
  Retrieve --> Check{Retrieved text answers the question?}
  Check -->|no, rewrite not used yet| Rewrite[Rewrite the query once]
  Rewrite --> Retrieve
  Check -->|no relevant allowed text| Refuse["I don't know"]
  Check -->|supported| Answer[Answer with document and section citations]
```

Retrieval filters by team before ranking. A query is rewritten at most once. Restricted document text is never logged, and raw API keys are never logged.

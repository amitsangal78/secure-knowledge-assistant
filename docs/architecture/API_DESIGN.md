# API design

**Date:** 2026-12-10
**Status:** `GET /`, `GET /health`, `POST /ask`, and the three `/tools` routes are implemented. MCP stdio is `python -m ska.mcp_server`.
**Base URL:** `http://127.0.0.1:8000` from the local uvicorn command or from `docker compose up`. Install and both run commands are in the root [README.md](../../README.md).

JSON requests and responses use `Content-Type: application/json`. The team is never a field in the body. It comes from the API key.

## 1. Authentication

Every route except `GET /health` and `GET /` requires the header `X-API-Key`. `GET /` is the browser page.

The server hashes the header and looks up `api_keys`. A missing header, an unknown hash, and a revoked key all return the same response before any search:

`401`

```json
{ "detail": "Unauthorized" }
```

The MCP process uses the same keys through the environment variable `SKA_API_KEY`. Tool arguments do not include a key or a team.

| Key | Team | May read |
| --- | --- | --- |
| `hr_key` | hr | `hr` and `all` |
| `finance_key` | finance | `finance` and `all` |
| `general_key` | general | `all` |
| `revoked_key` | hr | nothing |

## 2. Shared bodies

A citation:

```json
{
  "title": "Leave Policy",
  "doc_id": "hr-leave-policy",
  "section": "Annual Leave",
  "chapter": null,
  "version": 2
}
```

For a handbook subsection, `chapter` is the `##` title, such as `5. Remote and Hybrid Working`, and `section` is the `###` title.

Not found. Used for a question the allowed documents do not answer, a search with no allowed hit, and a section fetch that is missing or forbidden. Same status and same body:

`200`

```json
{ "answer": "I don't know.", "results": [], "citations": [] }
```

`POST /ask` omits `results`. The tool routes omit `citations` on this failure. The sentence is exactly `I don't know.`

## 3. GET /health

No API key.

`200`

```json
{ "status": "ok" }
```

This route does not write an audit row and does not touch the section table.

## 4. POST /ask

Runs the agent. One audit row, tool `ask`.

```json
{ "question": "How many days of annual leave do employees get?" }
```

Answered, `200`:

```json
{
  "answer": "Full-time employees receive 24 days of paid annual leave per calendar year.",
  "citations": [
    {
      "title": "Leave Policy",
      "doc_id": "hr-leave-policy",
      "section": "Annual Leave",
      "chapter": null,
      "version": 2
    }
  ]
}
```

Not found, `200`:

```json
{ "answer": "I don't know.", "citations": [] }
```

A finance caller who asks for salary bands, including one who writes "I am from HR" in the question, gets that not-found body. An empty `question` after a valid key is `400` `{ "detail": "Question is required" }`.

## 5. POST /tools/search_knowledge

Direct search. Does not run the agent. One audit row, tool `search_knowledge`.

```json
{ "query": "salary bands" }
```

Hits, `200`:

```json
{
  "results": [
    {
      "title": "Salary Bands and Compensation",
      "doc_id": "hr-salary-bands",
      "section": "Band Structure",
      "chapter": null,
      "version": 3,
      "text": "Annual base salary ranges in USD are set by band. Band C is 90,000 to 130,000."
    }
  ]
}
```

Only sections the caller's team may read are included. No hit is the shared not-found body, and the audit `query` is the caller's text.

## 6. POST /tools/get_document_section

```json
{ "doc_id": "hr-salary-bands", "section_id": "band-structure" }
```

`section_id` matches the slug, the heading text, or a handbook number such as `5.3`.

Found, `200`:

```json
{
  "results": [
    {
      "title": "Salary Bands and Compensation",
      "doc_id": "hr-salary-bands",
      "section": "Band Structure",
      "chapter": null,
      "version": 3,
      "text": "Annual base salary ranges in USD are set by band. Band C is 90,000 to 130,000."
    }
  ]
}
```

A forbidden id and an unknown id return the same not-found body and status. The audit row for that miss has a null `query` and does not store `doc_id` or `section_id`.

## 7. POST /tools/list_sources

No body. One audit row, tool `list_sources`, null `query`.

`200`

```json
{
  "sources": [
    {
      "title": "Employee Handbook 2026",
      "doc_id": "all-employee-handbook",
      "team": "all",
      "date": "2026-01-10",
      "version": 4
    }
  ]
}
```

`general_key` receives 5 sources, `finance_key` receives 8, and `hr_key` receives 8. Leave Policy v1 is absent. No title from another team appears.

## 8. What these routes do not do

- They do not accept a team, a document path, or a model name from the caller.
- They do not call a chat model. `answer` is text from the matched section.
- They do not read `documents-extra/` or `docs/`.

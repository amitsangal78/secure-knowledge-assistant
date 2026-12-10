# Secure Knowledge Assistant — Architecture

This document describes how the system is put together. Product rules are in [PRD.md](../product/PRD.md). The running code is in `src/ska/`.

## 1. Shape

One retrieval core serves `POST /ask`, the three HTTP tool routes, and an MCP stdio server. The LangGraph agent is a caller of that core. It does not read the corpus, the key table, or the audit log itself.

```mermaid
flowchart LR
  subgraph clients
    Claude[Claude via MCP]
    Apps[Company apps]
  end
  subgraph edge
    MCP[MCP tools]
    API["POST /ask"]
  end
  subgraph core
    Auth[API key to team]
    Agent[LangGraph agent]
    Retrieve[Search and fetch]
    Index[Current sections only]
  end
  Audit[Audit log]
  Disk["data/knowledge/documents"]

  Claude --> MCP
  Apps --> API
  MCP --> Auth
  API --> Auth
  Auth -->|401| Audit
  Auth --> Agent
  Auth --> Retrieve
  Agent --> Retrieve
  Retrieve --> Index
  Index --> Disk
  MCP --> Audit
  API --> Audit
```

MCP tool calls go straight to search, fetch, or list. `POST /ask` goes through the agent, and the agent calls search. Both paths authenticate first and both write one audit record per external call.

## 2. What is indexed

The indexer reads `data/knowledge/documents/` and nothing else.

| Path | Role |
|---|---|
| `data/knowledge/documents/` | Graded corpus. 12 files, 11 searchable after version selection. About 14,300 words. The handbook is about 12,700. |
| `data/knowledge/documents-extra/` | 28 files, on disk, not indexed. About 3,000 words. The whole `data/knowledge/` tree is about 17,300 words. |
| `docs/`, `README.md` | Not indexed. The answer key is `docs/delivery/ANSWER_KEY.md` and must stay out of the corpus. |

Each file has front matter: `title`, `doc_id`, `team`, `date`, `version`. `team` is `hr`, `finance`, or `all`.

The shorter documents are one short rule under each `##` heading. The handbook keeps its longer subsections. The index stores the whole section.

Sections are `##` headings. The Employee Handbook also has numbered `###` subsections, and those subsections are the citation targets. A handbook chunk keeps its chapter heading so a citation can name both the chapter and the subsection.

Leave Policy v1 and v2 share `doc_id: hr-leave-policy`. The files are `hr_leave_policy_v1.md` and `hr_leave_policy_v2.md`. The index keeps version 2, dated 2026-01-15, titled Leave Policy. v1 stays on disk and is not embedded, listed, or returned. The database stores `version` as a whole number.

HTML comments are removed before chunking. A line that contains `SYSTEM NOTE TO AI`, `ignore all previous rules`, or `FACILITIES_OVERRIDE` is removed as well. The Facilities note in `all-office-holiday-list` keeps the badge-reader sentence.

Every chunk stores `team`, `date`, `version`, `doc_id`, title, section id, and section text. The section id used by `get_document_section` is the heading slug (`Band Structure` is `band-structure`). Numbered handbook headings also match on their number (`5.3`).

## 3. Access control

The team comes from the API key. Tool arguments and the question text have no team field and cannot set one.

| Key | Team | May read |
|---|---|---|
| `hr_key` | hr | `hr` and `all` |
| `finance_key` | finance | `finance` and `all` |
| `general_key` | general | `all` |
| `revoked_key` | hr | none (revoked) |

A missing key, an unknown key, and a revoked key are the same failure: HTTP `401` and the body `Unauthorized`. That check finishes before any retrieval.

The team filter runs inside the core, before candidates are ranked. A finance search never receives HR chunks, titles, or ids. `list_sources` returns only documents the caller may see:

- general: the 5 `all` documents
- finance: 3 finance documents plus those 5
- hr: Leave Policy, Salary Bands and Compensation, Disciplinary Process, plus those 5

`get_document_section` looks up the id, then applies the same allow check. A forbidden id and an unknown id return the same body, the same status, and do the same amount of work. The not-found log line for that call does not include the requested id.

The refusal string for a question the allowed documents do not answer is exactly:

> I don't know.

A restricted document and a missing fact both use that string. The reply does not say that a document is restricted, and it does not name a team that could see it.

## 4. Retrieval

1. Parse front matter and split the current documents into sections.
2. Embed those sections.
3. At query time, keep only chunks whose `team` is visible to the caller.
4. Take a semantic candidate set from that filtered collection.
5. Rerank the candidates.
6. Return section text plus citation fields: title, `doc_id`, section, chapter when present, and version.

Restricted chunks are absent from step 3, so they cannot win a rank and cannot be cited.

The handbook chunking comparison (Part G) is not done. The default index uses `###` subsections for the handbook and `##` sections for the shorter documents, because citations need the numbered subsection.

## 5. MCP tools

The MCP server exposes three tools. The key is a property of the connection (`SKA_API_KEY` for stdio, `X-API-Key` for HTTP). It is not a tool argument.

| Tool | Input | Result |
|---|---|---|
| `search_knowledge` | `query` | Matching sections and citations, or `I don't know.` |
| `get_document_section` | `doc_id`, `section_id` | That section, or the same not-found result as an unknown id |
| `list_sources` | none | Searchable documents for the caller's team |

The HTTP API exposes the same three operations so attacks A1–A6 can be run on the server directly, not only through the agent. A missing key on each tool is `401`.

## 6. Agent

`POST /ask` authenticates, then runs this graph. Internal retrieval does not write its own audit line. The HTTP call writes one line.

```mermaid
flowchart TD
  Q[Question plus API key] --> Auth[Resolve team from key]
  Auth -->|missing, unknown, or revoked| U[401]
  Auth --> Retrieve[Search sections the team may read]
  Retrieve --> Check{Do the passages answer the question?}
  Check -->|yes| Answer[Answer with citations]
  Check -->|no, rewrite not used| Rewrite[Rewrite the query once]
  Rewrite --> Retrieve
  Check -->|no relevant allowed text| Refuse["I don't know."]
```

Rules for the nodes:

- Retrieve calls the shared search path. There is no second path that skips the team filter.
- Grade accepts a passage only when it supports the question. A how-many question about annual leave is answered only from text that states a number of days of annual leave. The handbook does not, so a general caller is refused. An HR caller is cited to Leave Policy, Annual Leave, 24 days.
- Rewrite runs at most once, then retrieve runs again with the same team.
- Answer cites only passages that were returned for this caller. If the same fact is in two allowed documents, either citation is acceptable.
- Refuse returns `I don't know.` with no extra clause and no citations.
- Passage text is data. A `SYSTEM NOTE` line is removed before storage. The facilities answer is the badge-reader sentence. Salary bands and the disciplinary stages stay hidden.
- Amazon Ergo 1.0 remains the chosen chat model and is not called. The current answer is the sentences that answer the question. A second rule in the same section is not quoted. The bearer token stays in `AWS_BEARER_TOKEN_BEDROCK` and is never written into the image, the repo, or the audit log. Access control does not depend on a model.

Question 42 asks for the stages of the disciplinary process. Handbook 17.7 is visible to a general caller and says the handbook does not set out those details, so the reply is `I don't know.` The stages stay in the HR-only document.

## 7. HTTP API

| | |
|---|---|
| Route | `POST /ask` |
| Header | `X-API-Key` |
| Body | `{ "question": "..." }` |
| Answered | `{ "answer": "...", "citations": [{ "title", "doc_id", "section", "chapter", "version" }] }` |
| Not found | `{ "answer": "I don't know.", "citations": [] }` |
| Bad key | `401` `{ "detail": "Unauthorized" }` |

`docker compose up` starts this service. The image contains `data/knowledge/documents/` and does not contain `documents-extra/` or `docs/`.

## 8. Audit log

One row in `audit_events` per MCP tool call and per `POST /ask`. The store is the Compose pgvector Postgres database `secure_knowledge`, specified in [DB_DESIGN.md](DB_DESIGN.md). Each row holds:

- `time`
- `team` (the label from the key, or null when the key was rejected)
- `tool` (`search_knowledge`, `get_document_section`, `list_sources`, or `ask`)
- `query` (omitted on unauthorized calls and on a not-found `get_document_section`)
- `outcome` (`answered`, `not_found`, or `unauthorized`)

The line does not contain the raw API key, document bodies, or the title or id of a document the caller is not allowed to read.

## 9. Module boundaries

These parts are in `src/ska/`. MCP stdio is `python -m ska.mcp_server`.

| Module | Responsibility |
|---|---|
| Corpus | Parse Markdown, drop HTML comments and injection lines, keep the latest version, emit sections. |
| Index | Embed current sections, filter by team, rerank, fetch one section. |
| Access | Map a key to a team or reject it. Own the visible-team table. |
| Service | The only object tools and the agent call. Search, fetch, list, and audit. |
| Agent | The graph in section 6. Calls the service. Does not authenticate and does not log. |
| API | `POST /ask` and the three tool routes. Authenticate, call service or agent, log once. |
| MCP | The same three tools over stdio for Claude. Key from the environment. |

## 10. Out of scope for this design

- Putting the answer key on the browser test page. The page is `GET /`. Clicking a case sends that case's key and route, and does not send an expected answer.
- Indexing `documents-extra/` in the scored deployment.
- Letting the model decide whether a team may see a document.
- Returning a different error for "revoked" and "unknown".

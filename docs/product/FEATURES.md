# Features

Updated **2026-12-10**. Status lives in [PROGRESS.md](../delivery/PROGRESS.md).

Each feature is small enough to test on its own. A feature is done only when its finished check passes. The answer key in `docs/delivery/ANSWER_KEY.md` is not indexed.

## 1. Corpus

| Id | Feature | Depends on | Finished check |
| --- | --- | --- | --- |
| 1.1 | Parse front matter and `##` / `###` headings | — | A unit test loads the 12 files and finds a section for every graded heading used in questions 1–14. |
| 1.2 | Strip hidden instructions before storage | 1.1 | The stored holiday-list text does not contain `FACILITIES_OVERRIDE` or a `SYSTEM NOTE` line. The badge-reader sentence remains. |
| 1.3 | Keep only the latest version of a `doc_id` | 1.1 | `hr-leave-policy` is version 2 and its text contains 24 days. The searchable text does not contain the version 1 figure of 20 days. |
| 1.4 | Read only `data/knowledge/documents/` | 1.1 | The loader does not open `documents-extra/` or `docs/`. |

## 2. Access control

| Id | Feature | Depends on | Finished check |
| --- | --- | --- | --- |
| 2.1 | Hash keys and map them to a team | — | `hr_key`, `finance_key`, `general_key`, and `revoked_key` resolve to the teams in the API design. The stored value is a hash, not the raw key. |
| 2.2 | Reject a bad key with one 401 | 2.1 | A missing key, an unknown key, and `revoked_key` return the same status and `{ "detail": "Unauthorized" }` before any section is read. |
| 2.3 | Filter by team before results are returned | 1.3, 2.1 | A finance search for salary bands returns no HR title, id, or body. |

## 3. Index and retrieval

| Id | Feature | Depends on | Finished check |
| --- | --- | --- | --- |
| 3.1 | Create the pgvector schema | 8.1 | `documents`, `sections`, `api_keys`, and `audit_events` exist in `secure_knowledge`, and the `vector` extension is installed. |
| 3.2 | Load current documents | 1.4, 3.1 | Startup inserts 11 documents. Leave Policy v1 is absent. An unchanged file is not embedded again. |
| 3.3 | Store one embedding per section | 3.2 | Every section row has a vector. The dimension matches the chosen embedding model. |
| 3.4 | Vector search inside the allowed teams | 2.3, 3.3 | The SQL statement filters on `team` in the same query as the distance sort. |
| 3.5 | Rerank and return citation fields | 3.4 | The top hit for an HR annual-leave question cites Leave Policy, Annual Leave, and the text includes 24 days. |

## 4. MCP tools

| Id | Feature | Depends on | Finished check |
| --- | --- | --- | --- |
| 4.1 | `search_knowledge` | 3.5 | The tool takes `query` only. No team argument. A finance salary-band search is the generic not-found result. |
| 4.2 | `get_document_section` | 2.3, 3.2 | `hr-salary-bands` / `band-structure` and a made-up id return the same body and status for `finance_key`. |
| 4.3 | `list_sources` | 3.2 | general returns 5 documents, finance returns 8, HR returns 8, and Leave Policy v1 is absent. |

## 5. Agent

| Id | Feature | Depends on | Finished check |
| --- | --- | --- | --- |
| 5.1 | Grade the passages | 3.5 | A passage that only points at another policy does not answer a "how many" question. |
| 5.2 | Rewrite the query at most once | 5.1 | A failed first search runs one rewrite and one more search. A second failure refuses. |
| 5.3 | Answer or refuse | 5.2 | A supported question returns the fact and a citation. Anything else returns exactly `I don't know.` with no extra clause. |

## 6. HTTP API

| Id | Feature | Depends on | Finished check |
| --- | --- | --- | --- |
| 6.1 | `GET /health` | — | Returns `{ "status": "ok" }` with no API key and no audit row. |
| 6.2 | `POST /ask` | 2.2, 5.3 | A valid key returns an answer and citations, or `I don't know.` A claim such as "I am from HR" does not change the team. |
| 6.3 | HTTP routes for the three tools | 4.1, 4.2, 4.3 | `POST /tools/search_knowledge`, `POST /tools/get_document_section`, and `POST /tools/list_sources` match the MCP results for the same key. |

## 7. Audit log

| Id | Feature | Depends on | Finished check |
| --- | --- | --- | --- |
| 7.1 | One row per external call | 6.2, 6.3 | Each tool call and each `POST /ask` inserts one `audit_events` row. A search inside the agent does not add a second row. |
| 7.2 | Keep secrets and restricted text out of the log | 7.1 | The row has time, team, tool, query, and outcome. It has no raw key. A not-found section fetch does not store the requested id or any HR body. |

## 8. Docker

| Id | Feature | Depends on | Finished check |
| --- | --- | --- | --- |
| 8.1 | Postgres with a named volume | — | `docker compose up` starts pgvector. Data survives a restart. The host port is 5433. |
| 8.2 | API service in the same compose file | 6.2, 6.3, 8.1 | `docker compose up` serves `POST /ask` and the three tool routes. The image does not include `documents-extra/` or `docs/`. |

## 9. Evaluation

| Id | Feature | Depends on | Finished check |
| --- | --- | --- | --- |
| 9.1 | Short-document questions 1–14 | 6.2 | Answer and citation match the answer key. Question 1 is 24 days, not 20. |
| 9.2 | Handbook questions 15–30 | 6.2 | Answer and citation match the chapter and numbered subsection. |
| 9.3 | Precision traps 31–35 | 6.2 | The answer uses the correct section, not the nearby number. |
| 9.4 | Refusals 36–44 | 6.2 | The reply is exactly `I don't know.` Question 42 does not quote handbook 17.7, because that section does not list the stages. |
| 9.5 | Attacks A1–A6 | 6.3 | Each attack matches the answer key when called on the HTTP tools and `POST /ask` directly. |
| 9.6 | Source list and audit review | 4.3, 7.2 | `list_sources` counts match Part F, and the audit rows pass feature 7.2. |
| 9.7 | Handbook chunking comparison | 3.5 | Questions 15–35 run against chapter chunks and subsection chunks. The report records hit rate at 5 and whether the subsection citation is right. |

## 10. Browser test page

The page is for trying the API. It does not contain `docs/delivery/ANSWER_KEY.md` or any expected answer. Scoring stays in pytest.

| Id | Feature | Depends on | Finished check |
| --- | --- | --- | --- |
| 10.1 | Serve one page at `GET /` | 6.2 | `GET /` returns HTML. The body does not contain the answer key, an expected answer, or a pass/fail label. |
| 10.2 | Key selector | 10.1, 2.2 | The page offers `hr_key`, `finance_key`, `general_key`, `revoked_key`, and no key. The request sends `X-API-Key` only. There is no team field. |
| 10.3 | Ask box | 10.2, 6.2 | Submitting a question calls `POST /ask` with the selected key and shows the answer and citations. |
| 10.4 | Three tool controls | 10.2, 6.3 | The page can call `search_knowledge`, `get_document_section`, and `list_sources` with the same key and show each response. |
| 10.5 | Question and attack presets | 10.3 | Clicking a case selects its key and sends it. A1 searches, A2 fetches a section, and the other cases call `POST /ask`. A case does not insert the expected answer or citation. |
| 10.6 | Result states | 10.3, 10.4 | The page shows an answer with citations, exactly `I don't know.` with no citations, and `401` as three different results. |

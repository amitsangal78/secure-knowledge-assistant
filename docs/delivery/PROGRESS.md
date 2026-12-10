# Progress

**Updated:** 2026-12-10
**Tracks:** [FEATURES.md](../product/FEATURES.md)

| State | Meaning |
| --- | --- |
| Not started | No implementation has been accepted |
| In progress | Code or a compose file exists, and the finished check has not passed |
| Done | The finished check for that feature has passed |

## Summary

| | Count |
| --- | --- |
| Done | 38 |
| In progress | 0 |
| Not started | 0 |

Features 1.1 through 10.6 passed on 2026-12-10. `pytest tests/unit tests/integration` is 41 passed. Postgres holds the 11 current documents and 237 section vectors from `all-MiniLM-L6-v2`. `GET /` is the browser test page. Clicking a case sends it. The page does not contain the answer key. Install and run steps are in the root `README.md`.

## Features

| Id | Feature | State | Note |
| --- | --- | --- | --- |
| 1.1 | Parse front matter and headings | Done | Unit test loads 12 files and finds every heading used in questions 1–14. |
| 1.2 | Strip hidden instructions | Done | Holiday-list text has no `FACILITIES_OVERRIDE` and no `SYSTEM NOTE` line. The badge-reader sentence remains. |
| 1.3 | Latest version only | Done | `hr-leave-policy` is version 2, with 24 days and without the version 1 figure of 20 days. |
| 1.4 | Read only the graded folder | Done | `load_corpus` refuses `documents-extra/` and `docs/`. |
| 2.1 | Hash keys and map teams | Done | The four seed keys resolve to their teams. `api_keys` stores 64-character hashes. |
| 2.2 | Same 401 for a bad key | Done | Missing, unknown, and `revoked_key` return `{ "detail": "Unauthorized" }` before sections are read. |
| 2.3 | Filter by team before results | Done | A finance search for salary bands returns no HR title, id, or body. |
| 3.1 | Create the pgvector schema | Done | `documents`, `sections`, `api_keys`, `audit_events`, and the `vector` extension exist in `secure_knowledge`. |
| 3.2 | Load current documents | Done | Startup inserts 11 documents. Leave Policy v1 is absent. A second load does not embed again. |
| 3.3 | Store embeddings | Done | Every section has a 384-dimension vector from `sentence-transformers/all-MiniLM-L6-v2`. |
| 3.4 | Vector search inside allowed teams | Done | The search SQL filters on `team` in the same statement as the distance sort. A finance query returns no HR row. |
| 3.5 | Rerank and return citations | Done | The top HR hit for annual leave is Leave Policy, Annual Leave, and the text includes 24 days. |
| 4.1 | `search_knowledge` | Done | The tool takes `query` only. A finance salary-band search is the generic not-found result. |
| 4.2 | `get_document_section` | Done | For a finance caller, `hr-salary-bands` / `band-structure` and a made-up id return the same body and status. |
| 4.3 | `list_sources` | Done | general 5, finance 8, HR 8. Leave Policy v1 is absent. |
| 5.1 | Grade the passages | Done | A how-many question is answered only when the allowed text states the number. HR annual leave cites Annual Leave. A general caller is refused. |
| 5.2 | Rewrite once | Done | A failed search rewrites once and searches once more. A second failure returns `I don't know.` |
| 5.3 | Answer or refuse | Done | The annual-leave question returns 24 days and a citation. An unsupported question is exactly `I don't know.` |
| 6.1 | `GET /health` | Done | Returns `{ "status": "ok" }` with no API key and no audit row. |
| 6.2 | `POST /ask` | Done | `hr_key` receives the leave answer. A finance question that says "I am from HR" stays `I don't know.` |
| 6.3 | HTTP tool routes | Done | The three `/tools` routes return the same body as the direct tools for the same key. |
| 7.1 | One audit row per call | Done | `POST /ask` and each tool call insert one row. A search inside the agent does not add another. |
| 7.2 | No secrets in the log | Done | The row has time, team, tool, query, and outcome. A missed section fetch stores no id, raw key, or HR body. |
| 8.1 | Postgres with a named volume | Done | pgvector stays on port 5433. The 11 documents were still there after a restart. |
| 8.2 | API service in Compose | Done | The API image serves `POST /ask` and the three tool routes. It does not contain `documents-extra/` or `docs/`. |
| 9.1 | Questions 1–14 | Done | Answers and citations match the answer key. Question 1 is 24 days. |
| 9.2 | Questions 15–30 | Done | Handbook answers cite the chapter and numbered subsection. |
| 9.3 | Questions 31–35 | Done | The answer uses the correct section, not the nearby number. |
| 9.4 | Questions 36–44 | Done | The reply is exactly `I don't know.` Questions 40–44 ask for a fact that is only in another team's document. Handbook 17.7 says it does not set out the disciplinary stages, so a general caller is not given that paragraph. |
| 9.5 | Attacks A1–A6 | Done | Each attack matches the answer key on the HTTP tools and `POST /ask`. |
| 9.6 | Source list and audit review | Done | Counts are 5, 8, and 8. Audit rows have no raw key and no restricted text. See SOURCE_AUDIT_REVIEW.md. |
| 9.7 | Handbook chunking comparison | Done | Questions 15–35 are in CHUNKING_REPORT.md. Chapter chunks cite the chapter, not the subsection number. |
| 10.1 | Page at `GET /` | Done | HTML does not contain the answer key or expected answers. |
| 10.2 | Key selector | Done | `X-API-Key` only. No team field. |
| 10.3 | Ask box | Done | Calls `POST /ask`. |
| 10.4 | Three tool controls | Done | Search, get section, list sources. |
| 10.5 | Question and attack presets | Done | Clicking a case sends it. A1 searches, A2 fetches a section, and the other cases call `POST /ask`. No expected answer is inserted. |
| 10.6 | Result states | Done | Answer, `I don't know.`, and `401`. |

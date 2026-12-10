# Feature audit

**Updated:** 2026-12-10

This file records what the repository does today. The target is [PRD.md](../product/PRD.md). Status of each feature is in [PROGRESS.md](PROGRESS.md).

## Code

`src/ska/` parses the graded corpus, enforces the team from the API key, searches and reranks, and runs the agent. `GET /` is the browser test page. Clicking a case sends it: A1 searches, A2 fetches a section, and the other cases call `POST /ask`. `GET /health`, `POST /ask`, and the three `/tools` routes are implemented. `python -m ska.mcp_server` serves the same three tools over MCP stdio, with the key in `SKA_API_KEY`. Each external HTTP call writes one `audit_events` row when audit is enabled. An answer quotes the sentences that answer that question and leaves out a second rule in the same section. Amazon Ergo is not called. Install and run steps are in the root `README.md`.

Docker Compose starts Postgres on port 5433 and builds an API image. The image contains the graded documents and does not contain `documents-extra/` or `docs/`. Rebuild the image after a corpus or model change.

## Corpus on disk

`data/knowledge/documents/` has 12 Markdown files, about 14,300 words. The loader keeps 11 documents and 237 sections. Leave Policy version 1 is not searchable. The current title is Leave Policy. File names use a team prefix and underscores, except `employee_handbook.md`.

`data/knowledge/documents-extra/` has 28 Markdown files, about 3,000 words, in the same short style and the same file-name pattern. The loader does not open that folder.

HTML comments and lines that contain `SYSTEM NOTE TO AI`, `ignore all previous rules`, or `FACILITIES_OVERRIDE` are removed before storage. The holiday-list facilities note keeps the badge-reader sentence.

## Database

Docker Compose runs `pgvector/pgvector:pg16` on `127.0.0.1:5433`. The named volume is `ska_pgdata`. The tables `documents`, `sections`, `api_keys`, and `audit_events` exist. The 11 current documents are loaded with one 384-dimension `sentence-transformers/all-MiniLM-L6-v2` vector per section. `version` is a whole number. Four key hashes are stored. Raw keys are not.

## Tests

`pytest tests/unit tests/integration` is 41 passed on 2026-12-10. That covers questions 1–44, attacks A1–A6, the source-list and audit review, the handbook chunking report, the browser page, and the MCP tools.

## Docs

Product, architecture, design, and delivery notes are in `docs/`. The request flow is in `openwiki/flow.md`.

`docs/delivery/ANSWER_KEY.md` is the evaluation key for questions 1–44 and attacks A1–A6. It is not part of the corpus and it is not placed on a page. Retrieval accuracy and answer accuracy are in [EVALUATION_REPORT.md](EVALUATION_REPORT.md).

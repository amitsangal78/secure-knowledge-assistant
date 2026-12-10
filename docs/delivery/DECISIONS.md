# Decisions

Updated **2026-12-10**. A new decision is added here when it is made, then the related document is updated.

| Date | Decision |
| --- | --- |
| 2026-12-09 | The product name is Secure Knowledge Assistant. |
| 2026-12-09 | The graded corpus is `data/knowledge/documents/`. `documents-extra/` is not indexed, so `list_sources` stays the published set. |
| 2026-12-09 | Leave Policy v1 and v2 share `hr-leave-policy`. Only version 2 is searchable. |
| 2026-12-09 | The team comes from the API key. The question cannot set it. |
| 2026-12-09 | A missing, unknown, and revoked key all return `401`. The refusal sentence is reserved for retrieval. |
| 2026-12-09 | The refusal sentence is exactly `I don't know.` A restricted document and a missing fact use that same sentence. |
| 2026-12-09 | There is no chat UI. |
| 2026-12-09 | HTML comments are removed before chunking. The holiday-list injection is not a passage. |
| 2026-12-09 | The answer key is [ANSWER_KEY.md](ANSWER_KEY.md). It must not be indexed or passed to the assistant. |
| 2026-12-09 | The chat model is Amazon Ergo 1.0 on Amazon Bedrock, inference profile `global.amazon.ergo-1.0`. This replaces the local Llama 3.2 1B server. Embeddings are a separate choice. The Bedrock bearer token is not stored in the repo. |
| 2026-12-09 | The section index, key table, and audit log use a pgvector Postgres container started by Docker Compose, host port `5433`, database `secure_knowledge`. This replaces both the SQLite file and the Homebrew Postgres on port `5432`. Markdown files stay the source of the policies. Raw API keys are stored only as hashes. |
| 2026-12-09 | HTTP tools are `POST /tools/search_knowledge`, `POST /tools/get_document_section`, and `POST /tools/list_sources`. The question route is `POST /ask`. The key header is `X-API-Key`. |
| 2026-12-10 | Section embeddings use `local-hash-v1`, dimension 384. The chat model stays Amazon Ergo 1.0. |
| 2026-12-10 | Section embeddings now use `sentence-transformers/all-MiniLM-L6-v2`, still 384 dimensions. The weights come from Hugging Face. The chat model stays Amazon Ergo 1.0. |
| 2026-12-10 | After the team-filtered vector search, hits are reranked by token overlap with the heading and the body. A passage that only points at another policy, or says the figures are not published, is not an answer. |
| 2026-12-10 | Question 42 for a general caller is `I don't know.` Handbook 17.7 says it does not set out the disciplinary stages. Those stages are only in the HR document, which a general key cannot read. |
| 2026-12-10 | The graded files were replaced. Titles and file names are the ones in [README.md](../../README.md). `documents-extra/` uses the same `team_name.md` pattern and is still not indexed. |
| 2026-12-10 | The holiday-list injection is a `SYSTEM NOTE` line, not only an HTML comment. Both are removed before a section is stored. The badge-reader sentence remains. |
| 2026-12-10 | `version` is stored as a whole number. A file value such as `3.1` is stored as `3`. Leave Policy version 2 still wins over version 1. |
| 2026-12-10 | Answers are sentences from the matched section. Amazon Ergo is the chosen chat model and is not called. |
| 2026-12-10 | The browser test page is `GET /`. It sends the question and the API key only. It does not contain [ANSWER_KEY.md](ANSWER_KEY.md) or the expected answers. |
| 2026-12-10 | The three tools are also an MCP stdio server: `python -m ska.mcp_server`. The key is `SKA_API_KEY`. Tool arguments do not include a team. |
| 2026-12-10 | An answer quotes the sentences that answer the question. A second rule in the same section, such as annual-leave carry-over on the "how many days" question, is not included. |
| 2026-12-10 | Clicking a case on `GET /` sends that case. A1 searches, A2 fetches a section, and the other cases call `POST /ask`. An empty Ask body is `400` `{ "detail": "Question is required" }`. |
| 2026-12-10 | Install and run steps live in the root `README.md`: a local virtualenv and uvicorn, `docker compose up` for Postgres and the API image, and MCP stdio. |

## Still open

- A public git repository and the screen recording on the release checklist.

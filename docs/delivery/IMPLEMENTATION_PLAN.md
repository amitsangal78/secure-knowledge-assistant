# Implementation plan

**Updated:** 2026-12-10
**Status:** Features 1–10 are done. The order follows [FEATURES.yaml](../product/FEATURES.yaml).

| Order | Feature | Depends on | State |
| --- | --- | --- | --- |
| 1 | Corpus index | — | Done |
| 2 | Access control | 1 | Done |
| 3 | Retrieval and rerank | 1, 2 | Done |
| 4 | MCP tools | 2, 3 | Done. HTTP routes and `python -m ska.mcp_server`. |
| 5 | LangGraph agent | 3 | Done |
| 6 | POST /ask | 2, 5 | Done |
| 7 | Audit log | 4, 6 | Done |
| 8 | Docker | 4, 6 | Done |
| 9 | Evaluation report | 4, 5, 6, 7 | Done. Questions 1–44, attacks A1–A6, the source review, and the chunking report. |
| 10 | Browser test page | 6 | Done. `GET /`. Clicking a case sends it. No answer key on the page. |

The chat model chosen for later is Amazon Ergo 1.0 on Bedrock. It is not called. Answers are sentences from the matched section. The index store is a pgvector Postgres container in Docker Compose. Section embeddings are `sentence-transformers/all-MiniLM-L6-v2` at 384 dimensions, then reranked by token overlap. See [DECISIONS.md](DECISIONS.md). The HTTP tool routes are implemented. MCP stdio is `python -m ska.mcp_server`.

Submit date: 10 Dec 2026.

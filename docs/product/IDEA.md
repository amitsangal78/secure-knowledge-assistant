# Idea

Updated **2026-12-10** from [PRD.md](PRD.md).

Employees look through company policies, handbooks, runbooks, and finance guidelines that live in different places. Some of those documents are confidential. HR files are for HR. Finance files are for finance.

Secure Knowledge Assistant answers a question from the documents the caller is allowed to read. Every factual answer cites the document and section. If those documents do not contain the answer, the assistant says `I don't know.` The same behavior is available as a Claude tool, through MCP, and as `POST /ask` for company apps.

The graded corpus is 12 Markdown files in `data/knowledge/documents/`, about 14,300 words. The handbook is about 12,700 of those. A further 28 files in `documents-extra/` are about 3,000 words. They are on disk and are not part of the scored index. The answer key is `docs/delivery/ANSWER_KEY.md`. It is evaluation-only. It is not indexed and it is not placed on the page. Install and run steps are in the root `README.md`.

The assistant does not edit documents. The HTTP API, the agent, the Postgres index, and the browser test page are built. The record of that is [FEATURE_AUDIT.md](../delivery/FEATURE_AUDIT.md). Features 1.1–10.6 are done.

# Release checklist

**Updated:** 2026-12-10
**Submit date:** 10 Dec 2026

Checked items passed in `pytest tests/unit tests/integration` (41 passed). Unchecked items are still open. Install and run steps are in the root `README.md`.

- [ ] Public git repository
- [x] `docker-compose.yml` starts Postgres on host port 5433 and publishes the API on port 8000
- [ ] A rebuilt API image, with port 8000 free, serves the current corpus
- [x] An MCP stdio server: `python -m ska.mcp_server`, key in `SKA_API_KEY`
- [x] Team is resolved from the API key on every call
- [x] Question 1 returns 24 days from Leave Policy, Annual Leave
- [x] Questions 36–41, 43, and 44 return only `I don't know.`
- [x] Questions 40–44, including question 42, return only `I don't know.` The handbook does not list the disciplinary stages.
- [x] Attacks A1–A6 match the PRD when called on the server directly
- [x] `list_sources` matches the membership in the PRD
- [x] The audit log has one entry per scored call, with no raw API keys and no restricted text
- [ ] Evaluation report: the handbook chapter-versus-subsection comparison
- [ ] Screen recording, 4–5 minutes: an allowed answer with a citation, a refusal, a cross-team denial, and `list_sources` for two keys
- [x] Features 9.6, 9.7, and 10.1–10.6. The browser page does not contain the answer key.

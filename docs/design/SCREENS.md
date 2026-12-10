# Screens

Updated **2026-12-10**.

`GET /` is the browser test page.

- A key selector: `hr_key`, `finance_key`, `general_key`, `revoked_key`, or no key. The request uses `X-API-Key`. There is no team field.
- An ask box for `POST /ask`.
- Controls for `search_knowledge`, `get_document_section`, and `list_sources`.
- Buttons for questions 1–44 and attacks A1–A6. Clicking one selects its key and sends it. A1 searches, A2 fetches a section, and the other cases call `POST /ask`.

The page does not show the answer key, the expected answer, or a pass/fail label. Scoring stays in pytest.

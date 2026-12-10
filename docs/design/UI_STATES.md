# UI states

Updated **2026-12-10**.

`GET /` shows three results:

| Result | What the caller sees |
| --- | --- |
| Answered | The JSON returned by the API, including citations or tool hits. |
| Not found | Exactly `I don't know.` and no citations. |
| Unauthorized | `401 Unauthorized` and `{ "detail": "Unauthorized" }`. |

These are the same three responses in [API_DESIGN.md](../architecture/API_DESIGN.md). An Ask with an empty question is a fourth result: `400` and `{ "detail": "Question is required" }`. Clicking A1, A2, or A3 does not send that empty Ask. A1 searches, A2 fetches the section, and A3 asks the identity-claim question.

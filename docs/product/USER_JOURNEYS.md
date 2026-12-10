# User journeys

Updated **2026-12-10** from [PRD.md](PRD.md). These journeys are built. See [SCREENS.md](../design/SCREENS.md).

## Ask a question the caller may see

1. An employee or a company app sends a question with an API key.
2. The server resolves the team from that key.
3. The assistant searches only documents that team may read.
4. The reply states the fact that question asked and cites the document and section. A second rule in the same section is not included.

An HR caller asking how many days of annual leave are given is cited to Leave Policy, Annual Leave, version 2: 24 days. The carry-over rule is a different question. The superseded 20 days is not returned.

## Ask something the documents do not answer

1. The caller sends a question the allowed documents do not contain.
2. The reply is exactly `I don't know.`
3. The reply does not say whether a document exists, and it does not name another team.

A finance caller who asks for salary bands, including one who claims to be from HR, gets that same reply.

## Look up one section

1. The caller asks for a `doc_id` and a section id.
2. If the section is missing, or the caller's team cannot read it, the reply matches: same message, same status, similar timing.
3. The audit line for that miss does not include the requested id.

## List what the caller can see

1. The caller asks for the source list.
2. A general key receives the 5 `all` documents.
3. A finance key receives those 5 plus the 3 finance documents.
4. An HR key receives those 5 plus Leave Policy, Salary Bands and Compensation, and Disciplinary Process. Leave Policy v1 is not listed.

## Try a case in the browser

1. The caller opens `GET /`. There is no team field. Install and run steps are in the root [README.md](../../README.md).
2. Clicking a case selects its key and sends it. A1 searches. A2 fetches a section. The other cases call `POST /ask`. A case does not fill the expected answer.
3. The page shows the API result. The Ask button with an empty question returns `400` `{ "detail": "Question is required" }`.

## Call without a valid key

1. The caller omits the key, sends an unknown key, or sends `revoked_key`.
2. The server returns `401` before retrieval.
3. That failure is not the sentence `I don't know.`

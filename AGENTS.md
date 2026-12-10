# Agent guide

Start with this file, then the document that owns the change.

- `docs/product/` says what Secure Knowledge Assistant is. `FEATURES.yaml` is the build list.
- `docs/architecture/` says how it runs, what it stores, and which contracts exist.
- `docs/design/` says what the screens are. The browser test page is `GET /`.
- `docs/delivery/FEATURE_AUDIT.md` says what the code does today.
- `docs/delivery/PROGRESS.md` says which feature is in progress.

The PRD, architecture, and API design are the target. They are not proof that a feature is finished. The feature audit is the implementation record.

Do not index `docs/`, `README.md`, `AGENTS.md`, or the answer key. The indexer reads `data/knowledge/documents/` only. `data/knowledge/documents-extra/` stays out of the scored index.

The team comes from the API key. Do not take it from the question. A restricted document and a missing document return the same `I don't know.` Permissions are enforced in server code.

Application code is in `src/ska/`. Install and run steps are in `README.md`. Features 1.1–10.6 are done. The browser page must not contain the answer key. Clicking a case sends that case's route. Update `PROGRESS.md` when a feature changes, and record the result in `FEATURE_AUDIT.md`.

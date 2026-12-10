# Database design

**Date:** 2026-12-10
**Status:** The tables exist in `secure_knowledge`. The 11 current documents and their section vectors are loaded.
**Engine:** The `pgvector/pgvector:pg16` image, started by `docker compose up`. Postgres 16 keeps its data at `/var/lib/postgresql/data`, which is the named volume `ska_pgdata`. That volume is not a folder in the repo, so a restart does not wipe the database and does not hit the Postgres 18 image path change. The container listens on port 5432 and is published on the host at `127.0.0.1:5433`.

The Homebrew PostgreSQL 18 already on `127.0.0.1:5432` stays as it is. It has no `vector` extension, and it holds the invoice, DocYard, and open-agent databases. This project does not connect to it.

The database name is `secure_knowledge`. The app reads `DATABASE_URL`. The password is supplied by the compose environment and is not committed. The first migration runs `CREATE EXTENSION IF NOT EXISTS vector`.

## 1. What is not in the database

The Markdown files remain the source of the policies.

| Path | Role |
| --- | --- |
| `data/knowledge/documents/` | Graded corpus. Read on startup. Not the editable source. |
| `data/knowledge/documents-extra/` | On disk. Never loaded. |
| `docs/`, including the answer key | Not loaded. |

Leave Policy v1 is read only long enough to lose to v2. No v1 row is inserted. HTML comments and `SYSTEM NOTE` lines are removed before insert, so `FACILITIES_OVERRIDE` is not stored. `version` is a whole number. The Bedrock bearer token is not a column. Section embeddings are `sentence-transformers/all-MiniLM-L6-v2` at 384 dimensions.

## 2. Tables

```mermaid
erDiagram
  documents ||--|{ sections : has
  documents {
    text doc_id PK
    text title
    text team
    text doc_date
    int version
    text content_hash
  }
  sections {
    int id PK
    text doc_id FK
    text team
    text heading
    text chapter
    text slug
    text section_number
    text body
    vector embedding
  }
  api_keys {
    text key_hash PK
    text team
    text status
  }
  audit_events {
    bigint id PK
    timestamptz event_time
    text team
    text tool
    text query
    text outcome
  }
```

`sections.team` is a copy of `documents.team`. Search filters on that column in the same statement as the distance sort, so a finance query never receives an HR row.

## 3. documents

One row per searchable document. Latest version only.

| Column | Type | Notes |
| --- | --- | --- |
| `doc_id` | text, primary key | `hr-leave-policy` is v2 only. |
| `title` | text, not null | |
| `team` | text, not null | `hr`, `finance`, or `all` |
| `doc_date` | text, not null | Front-matter `date` |
| `version` | integer, not null | |
| `content_hash` | text, not null | Unchanged hash skips re-embedding. |

`list_sources` returns `title`, `doc_id`, `team`, `doc_date`, and `version` where `team` is in the caller's allowed set. Expected counts: general 5, finance 8, HR 8.

## 4. sections

One row per citeable heading. Handbook rows are `###` subsections and keep the parent chapter title in `chapter`. Shorter documents are one row per `##` heading, and `chapter` is null.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | integer generated as identity, primary key | |
| `doc_id` | text, not null | References `documents.doc_id` |
| `team` | text, not null | Same value as the parent document |
| `heading` | text, not null | `Annual Leave` or `5.3 Working Abroad` |
| `chapter` | text | Handbook chapter only |
| `slug` | text, not null | `band-structure` |
| `section_number` | text | `5.3` when the heading has one |
| `body` | text, not null | Comment-free section text, including the practice paragraphs |
| `embedding` | vector(384), not null | `sentence-transformers/all-MiniLM-L6-v2` in `src/ska/textutil.py` |

Unique key: (`doc_id`, `slug`).

Nearest-neighbour search:

```sql
SELECT s.heading, s.chapter, s.body, s.slug, d.title, d.doc_id, d.version
FROM sections AS s
JOIN documents AS d ON d.doc_id = s.doc_id
WHERE s.team = ANY ($allowed)
ORDER BY s.embedding <=> $query
LIMIT 20;
```

`$allowed` is the caller's teams, for example `finance` and `all`. The `WHERE` is part of this statement. The query is not "top 20 in the whole table, then drop HR rows." An HNSW index on `embedding` can be added after `N` is known. The team predicate stays in the query either way.

`get_document_section` selects by `doc_id` plus `slug`, heading, or `section_number`, and the same team predicate. No visible row produces the shared not-found response. The attempted id is not inserted into `audit_events`.

## 5. api_keys

| Column | Type | Notes |
| --- | --- | --- |
| `key_hash` | text, primary key | SHA-256 of the key. The raw key is not stored. |
| `team` | text, not null | `hr`, `finance`, or `general` |
| `status` | text, not null | `active` or `revoked` |

Seed hashes for `hr_key`, `finance_key`, `general_key`, and `revoked_key`. A missing hash, an unknown hash, and `revoked` all stop before any select on `sections`. The result is `401` with the same message in all three cases.

`general` is a caller team. Document teams remain `hr`, `finance`, and `all`.

## 6. audit_events

One row per MCP tool call and per `POST /ask`. A search inside the agent does not add a second row.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | bigint generated as identity, primary key | |
| `event_time` | timestamptz, not null, default `now()` | UTC |
| `team` | text | Null when the key was rejected |
| `tool` | text, not null | `search_knowledge`, `get_document_section`, `list_sources`, or `ask` |
| `query` | text | Null on `401`, and null on a not-found `get_document_section` |
| `outcome` | text, not null | `answered`, `not_found`, or `unauthorized` |

No column for the API key, the section body, or a document id the caller cannot see.

## 7. Startup

1. Connect to `secure_knowledge` on the compose Postgres service. From the host that is `127.0.0.1:5433`.
2. Create the extension and the tables if they are missing.
3. Parse `data/knowledge/documents/` only.
4. Keep the higher version of each `doc_id`.
5. Replace a document and its section rows when `content_hash` changed.
6. Delete a database document that is no longer in the parsed set.
7. Do not open `documents-extra/` or `docs/`.

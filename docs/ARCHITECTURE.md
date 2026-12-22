# TraceAI — Architecture

TraceAI is a local-first modular monolith. The browser talks to a same-origin Next.js route handler, which forwards requests to FastAPI. SQLAlchemy persists workspaces, memberships, projects, normalized log batches, source snapshots, investigations and audits in PostgreSQL. Redis stores rate-limit counters and revoked JWT identifiers. Alembic applies schema changes and activates pgvector. Dense vector retrieval is not part of this MVP; retrieval uses TF-IDF in memory.

```mermaid
flowchart LR
  UI[Next.js dashboard] --> API[FastAPI]
  API --> RBAC[Workspace and project authorization]
  RBAC --> DB[(PostgreSQL + pgvector)]
  RBAC --> Redis[(Redis)]
  API --> Parser[Log parser and redactor]
  API --> Import[Read-only source import]
  Import --> GH[Public GitHub API]
  Parser --> DB
  Import --> DB
  DB --> Engine[Investigation engine]
  Engine --> ML[Isolation Forest]
  Engine --> TFIDF[Lexical source retrieval]
  Engine --> Rules[Symptom signatures]
  Engine -->|opt-in evidence| LLM[Configured local Ollama]
  Engine --> DB
  DB --> UI
```

## Investigation pipeline
1. Parse normalized log records from bounded uploaded content; mask common secret forms, preserve stable batch-local IDs, severity and parseable timestamps.
2. Group warning/error templates via normalized text. Build input-order windows (20 records for batches with at least 160 records, otherwise 5). Require at least 6 windows.
3. Fit Isolation Forest on error ratio, warning ratio, distinct-template ratio and most-frequent-template ratio. Negative decision-function output produces an anomaly flag. Scores are not calibrated probabilities.
4. Match explicit failure signatures on non-INFO/DEBUG records, rank by match count and retain referenced log IDs. Return no supported hypothesis when no signature matches.
5. Split selected source snapshot into overlapping 45-line chunks; retrieve top 6 positive TF-IDF cosine matches using supporting log text. File path/line ranges refer to the masked snapshot, not necessarily the original if multiline redaction changed formatting.
6. Provide troubleshooting recommendations attached to each matched signature. Do not execute code or apply changes.
7. Optional local LLM adds a short interpretation of limited retrieved evidence. Output must reference existing evidence IDs; supporting entailment is not guaranteed.
8. Persist a JSON report including limitations, anomaly windows, evidence and snapshot IDs.

## Permissions
Owner/admin/developer can upload logs, import source, load demos and create projects/investigations. Viewer can read project evidence and persisted reports. Owners/admins manage members and read audit logs; admin cannot grant admin. All paths are explicitly scoped by workspace and project, and batch/snapshot/report lookups enforce project ownership. Roles come from database membership, not JWT claims.

## API
Prefix /api/v1:
- GET /health, /ready
- POST /auth/register, /auth/login, /auth/logout; GET /auth/me
- GET /workspaces; GET/POST /workspaces/{wid}/projects, /members; GET /workspaces/{wid}/audit

Prefix /api/v1/workspaces/{wid}/projects/{pid}:
- GET/POST /logs; GET /logs/{batch_id}?offset=0&limit=100
- GET/POST /sources; POST /github
- POST /demo
- GET/POST /investigations; GET /investigations/{report_id}

Mutating requests require X-TraceAI-Request: 1 and valid workspace authorization where applicable. No permissive CORS. OpenAPI docs at localhost:8000/docs.

## Security and operational limitations
- Argon2id password hashes, short-lived signed JWT in HttpOnly SameSite=Strict cookie; secure-cookie production setting. Redis auth rate limits and revocation fail closed. Local HTTP only on loopback; production HTTPS and least-privilege service credentials are not provided.
- Request-body limit at Next proxy; direct API also rejects oversized declared lengths. Pydantic and ingestion enforce bounded content. This is not production-grade DoS protection.
- Secret masking is best effort. Source is stored as read-only text, never checked out or executed; path and format allowlists and byte limits apply. GitHub fetches use a fixed API host with no redirects. Public API rate limits apply.
- Optional LLM evidence is untrusted, so no tools or execution are exposed. Prompt injection cannot be eliminated merely by instructions. Output is shown as untrusted text. Model response validation does not establish correctness.
- Audit is append-only at API level, not tamper-proof. No deletion/retention API, email verification, password reset, refresh tokens, invitation acceptance, backups, private GitHub OAuth, or independent penetration testing. Add governance before storing production logs.
- Redis and PostgreSQL not published to the host in Compose. Local app ports bind loopback. The test-only server configurations used temporary isolated ports and are not shipped.

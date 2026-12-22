# TraceAI — Software Incident Intelligence

**v0.2.0 + Investigation Update | Internship-ready, local-first MVP**

TraceAI helps engineers investigate software failures by analyzing application logs, detecting anomalous behavior, retrieving related source-code evidence, ranking probable causes and suggesting next troubleshooting steps. It produces a saved, exportable investigation report.

[Earlier MVP investigation screenshot](docs/screenshots/investigation.png) (before the current interface redesign).

## Quick start on Windows

1. Clone this repository or download and extract its ZIP. Open PowerShell in the **TraceAI** folder (contains docker-compose.yml).
2. Start Docker Desktop in Linux-container mode. The first build needs access to public container images and package registries.
3. Run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Setup-TraceAI.ps1
```

The script generates local secrets in an ignored .env file, builds the images, applies Alembic migrations and waits for infrastructure health. It preserves any existing .env. If upgrading a previous local deployment, back up your database and retain the same .env and volumes; never overwrite credentials with new random values for an existing database.

4. Open **http://localhost:3000**. Register a new account (password at least 12 characters).
5. Create a project (for example, Billing API), then choose **Investigator**.
6. Choose **Connection pool failure**, click **Load demo**, then **Run investigation**.

You should see a synthetic 240-record batch with 20 error events, one anomalous window, a probable database connection-pool hypothesis and source/log references. No code is executed. Try the other five demo scenarios.

## Analyze your own application

1. On Investigator, choose the project and open **Log explorer**.
2. Upload a TXT/LOG/JSON/JSONL/CSV file or paste logs. Supported structured fields: timestamp/time/ts, level/severity, message/msg/error and service/logger. CSV requires message or msg column.
3. Open **Source code**. Upload supported source files or enter a public GitHub repository in owner/repository format. The GitHub importer saves a bounded subset of supported files from the latest default-branch commit, with its revision ID. It does not clone or execute repositories. Public API limits may interrupt the import; local file upload works offline.
4. Select the imported batch and snapshot (or Logs only). Click **Run investigation**.
5. Review ranked hypotheses, log references, source snippets with line ranges, and the evidence timeline. Export Markdown or JSON for an incident report, or reopen saved investigations. Use Compare to select a baseline report from the same project.

Limits: 1 MB and 5,000 records per batch; up to 30 local source files, 100 KB/file, 600 KB total. GitHub import selects at most 15 files from the repository tree. At most 40 batches, snapshots and reports each per project (local MVP quota). There are no deletion or retention-management endpoints yet.

**Remove secrets and personal data before upload.** Built-in masking is best effort, not guaranteed to detect every sensitive value. Uploaded evidence is stored in the local database and available to authorized workspace members.

## What is implemented

- Auth, private workspaces, owner/admin/developer/viewer RBAC, projects and audit history.
- Parsing, normalization, severity summaries, best-effort secret masking, recurring template grouping and paged log explorer.
- Scikit-learn Isolation Forest for input-order log windows; anomaly scores are not causal probabilities.
- Read-only GitHub import and local source uploads, Python AST symbol extraction, TF-IDF lexical source retrieval.
- Evidence-linked hypothesis ranking via explicit symptom signatures and matching-record counts, troubleshooting recommendations, selected-log timeline.
- Persistent investigation history, Markdown and JSON reports, responsive engineering workspace, six reproducible synthetic incidents.
- Full-batch search by severity, message, service, timestamp or record ID; before/after comparisons of error rates, anomaly windows and ranked failure signatures.
- Optional retrieval-augmented local Ollama interpretation. No mandatory paid model, API or subscription.

The offline engine combines real machine learning with transparent rules and lexical search. It does not require a large language model to work. pgvector is installed and tested as an infrastructure prerequisite; dense embedding storage and retrieval are deferred. The system does not automatically apply patches.

## Optional local LLM

The main workflow works fully without Ollama. To enable optional model-generated explanations, install and start Ollama on your development machine and download a code-capable model suitable for your hardware. Use the exact model name shown by your local Ollama installation.

Set these in the ignored root .env:
```
OLLAMA_URL=http://host.docker.internal:11434
OLLAMA_MODEL=<your installed model name>
```
Restart the backend with `docker compose up -d --build backend`. Check **Use configured local Ollama model** before running an investigation. The backend sends a limited set of retrieved, masked evidence to the configured model endpoint; only use a trusted locally hosted endpoint. Configure networking so the Docker backend can reach it, without making Ollama publicly accessible. If unavailable or invalid, the offline report is preserved. The integration was tested with mocked model responses, not live inference. Citations are checked for existence, not factual accuracy.

## Verification and commands

**Latest verification: 62 automated backend tests passed**, plus Next.js production build, TypeScript validation and browser integration with actual PostgreSQL, pgvector and Redis. See [feature update and verification](FEATURE-UPDATE.md) for the latest scope and limitations. The older [verification report](VERIFICATION.md) documents the original MVP.

Default Compose exposes API port 8000; the previous Windows update used a customized port 8010, which the dashboard API Docs shortcut opens. With the default port, access API docs directly at http://localhost:8000/docs.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Verify-TraceAI.ps1
docker compose ps
docker compose logs -f backend
docker compose down
```

The smoke script uses Python if installed; it exercises the actual Next.js proxy, auth, demo creation, investigation, persistence and logout. `docker compose down` preserves volumes. **Do not use `docker compose down -v` unless permanent data deletion is intended.**

### Backend tests and synthetic evaluation
From the repo root:
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m app.evaluation.benchmark
cd ..
```
Target Python 3.11; local verification used 3.12.16. Benchmark fixtures deliberately align with the diagnostic signatures: this is a sanity check, not a held-out production benchmark.

Frontend:
```powershell
cd frontend
npm ci
npm run build
npm run typecheck
cd ..
```
Target Node 22; local verification used Node 24.24.0.

Optional browser smoke against a running stack:
```powershell
python -m pip install playwright
python -m playwright install chromium
python scripts/browser_mvp.py
```

Read [VERIFICATION.md](VERIFICATION.md) for actual test results, including real PostgreSQL, pgvector, Redis, live public GitHub import and browser checks. Docker Compose and Windows scripts remain unexecuted in the build workspace. GitHub Actions is configured, not yet executed remotely.

## Linux/macOS

From the extracted repo root, **only for a fresh install**:
```bash
python3 -c 'import secrets; print("POSTGRES_PASSWORD="+secrets.token_hex(32)); print("JWT_SECRET="+secrets.token_hex(32))' > .env
docker compose up -d --build --wait
python3 scripts/smoke.py
```

## Architecture and further work

FastAPI, SQLAlchemy, Alembic, PostgreSQL/pgvector, Redis, scikit-learn, Next.js, TypeScript, Docker Compose. No mandatory paid AI service.

- [Architecture and API](docs/ARCHITECTURE.md)
- [Scope and roadmap](docs/ROADMAP.md)
- [Synthetic benchmark result](docs/benchmark-results.json)
- [Verification](VERIFICATION.md)

License: Apache-2.0 (proposed project license, review before public publishing).

This is an internship-ready MVP, not a production-certified platform. No automatic fix execution, live distributed observability, full semantic embedding pipeline, calibrated causal probabilities or independent penetration test.

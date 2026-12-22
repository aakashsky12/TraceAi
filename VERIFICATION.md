# TraceAI v0.2.0 — Verification report

## Actual results

| Check | Result and evidence |
|---|---|
| API/unit suite | **58 passed**, 0 failures (SQLite and fake Redis); includes original 22 and 36 new cases |
| Next.js production build | PASS (Next.js 15.5.31) |
| TypeScript | PASS |
| Alembic SQLite migration upgrade/downgrade | PASS |
| Real PostgreSQL 16.2 | PASS; migration upgrade and schema drift check |
| Real pgvector 0.6.2 | PASS; extension enabled, vector distance expression returned 1.0 |
| Real Redis 6.2.14 | PASS; readiness, authentication rate limit, JWT revocation |
| Full application HTTP integration | PASS with real PostgreSQL, Redis and Next.js/FastAPI |
| Browser end-to-end | PASS with real database services; demo, investigation, log/code evidence, JSON download, manual log/source upload, mobile viewport, logout/login and saved investigation recovery |
| Public GitHub importer | PASS; live read-only import of psf/requests snapshot (commit prefix 76dfda3dbbe3, 15 source files); endpoint wiring also mock-tested |
| LLM output validation and fallback | PASS with mocked Ollama responses; actual model inference NOT RUN |
| Controlled synthetic benchmark | 6/6 expected top hypotheses and source hits; 6/6 injected anomalous windows identified, no false positives in these fixtures |
| Docker Compose/image build | NOT RUN (Docker CLI unavailable) |
| Windows scripts | NOT RUN (PowerShell unavailable) |
| Target Python 3.11 and Node 22 | NOT RUN; used Python 3.12.16 and Node 24.24.0 |
| Target Redis 7 container | NOT RUN; live integration used Redis 6.2.14 |
| Remote GitHub Actions CI | NOT RUN; workflow included |
| Production security review | NOT PERFORMED |

The automated suite uses SQLite and fake Redis for quick repeatability; the separate full-stack check ran actual PostgreSQL and Redis binaries in the same environment, including actual pgvector. Docker Compose configuration remains unverified. No test data, external repository source, local credentials, or temporary server binaries are included.

## Synthetic evaluation — scope

The six scenarios each contain 240 log records with one injected 20-error window. The failure strings intentionally match the rule signatures. On these fixtures top-1 and top-3 hypothesis accuracy, source-hit rate, anomaly precision, recall and F1 are all 1.0. These are **sanity checks**, not held-out/real-world accuracy. No claim is made that TraceAI reliably locates actual root causes in unseen systems. See docs/benchmark-results.json.

## Reproduce

- Backend: cd backend, python -m pytest -q
- Benchmark: cd backend, python -m app.evaluation.benchmark
- Frontend: cd frontend, npm ci, npm run build, npm run typecheck
- Full integration: start the stack following README, run python scripts/smoke.py
- Browser tests: python scripts/browser_mvp.py (install optional Playwright/Chromium first)

The first expanded test run caught an incorrectly extracted workspace ID inside a viewer test; corrected test and reran successfully. The UI chart was updated to use genuine zero-height bars for zero errors and the final browser flow reran against live PostgreSQL and Redis. Two upstream deprecation warnings were emitted by pytest/Starlette; no test failures remained.

## Actual screenshots (synthetic project, real infrastructure)

![Investigation](docs/screenshots/investigation.png)

![Code evidence](docs/screenshots/code-evidence.png)

![Mobile](docs/screenshots/mobile.png)

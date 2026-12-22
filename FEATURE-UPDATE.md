# TraceAI investigation workflow update

This patch includes the redesigned engineering interface plus three investigation enhancements. It applies to the existing v0.2.0 MVP, with or without the previous frontend-only patch. It does not replace Compose, .env, secrets, volumes, or the Ollama configuration.

## Features
- **Full-batch search:** Log Explorer searches the entire selected batch (up to 5,000 records) by message, service, timestamp or record ID. Severity filters apply before pagination. The summary still describes the complete batch.
- **Incident comparison:** In a saved investigation, select Compare, then a different saved report from the same project. Compare absolute counts, error rates (error/critical events divided by total records), percentage-point changes, anomaly windows and reported failure signatures. Viewers can read comparisons; cross-project and cross-workspace reports are denied. Neither report is changed.
- **Markdown export:** Download the selected report with summary, metrics, hypotheses, log evidence, source references, model interpretation (if generated) and limitations. Existing JSON export remains available.

## Apply on Windows
Download the ZIP and open PowerShell from your existing TraceAI project:
```powershell
cd "$HOME\Downloads\TraceAI-MVP\TraceAI"
Expand-Archive -Path "$HOME\Downloads\TraceAI-Investigation-Update.zip" -DestinationPath (Get-Location).Path -Force
docker compose up -d --build --wait backend frontend
docker compose ps
Invoke-RestMethod "http://localhost:8010/api/v1/ready"
```

Open http://localhost:3000 and hard refresh with Ctrl+F5. The API shortcut uses port 8010 to match your local setup. No schema migration is required for this feature update. Do not delete Docker volumes.

## Demo walkthrough
1. Create or select a project.
2. Load a controlled failure demo and run the investigation.
3. In Log Explorer, search for the failure keyword even if it occurs beyond the first 100 records.
4. Load a second scenario or upload a post-fix log batch and run another investigation.
5. Open Compare on the second saved report and select the first as baseline.
6. Export Markdown or JSON as needed.

## Verification of this update
- Backend suite: **62 passed**, 2 upstream deprecation warnings, no failures. SQLite and fake Redis used for automated API tests.
- Next.js production build and TypeScript: passed.
- Browser end-to-end: passed using actual PostgreSQL 16.2, pgvector, Redis 6.2.14, FastAPI, Next.js and Chromium. Exercised full-batch query, combined filters, zero results, comparison across two reports, normalized rate delta, new and absent reported signatures, Markdown/JSON downloads, manual upload, login, persistence and 390px mobile overflow check.
- Target Python 3.11 Docker environment and Windows rebuild: not run here. Local test runtime Python 3.12. Live Ollama inference was not retested.
- No paid services or new dependencies required.

## Limitations
Before/after comparisons are descriptive, not proof that a fix worked. Different workloads and sample sizes may make rates incomparable. A missing signature may simply be absent from the top-ranked hypotheses. The static/offline engine still produces hypotheses, not guaranteed root causes. Search is bounded by the existing upload limit; no indexing or live streaming is added. Exported reports can contain sensitive project data despite best-effort redaction; review before sharing.

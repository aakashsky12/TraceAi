# Accelerated MVP scope

| Original phase | v0.2.0 implementation | Deferred |
|---|---|---|
| 1 Foundation | JWT, RBAC, projects, audit, SQLAlchemy, Alembic | Production identity & deployment |
| 2 Log intelligence | Batch uploads, normalization, templates, explorer, best-effort redaction | Streaming ingestion, richer multiline parsing |
| 3 ML | Isolation Forest, synthetic evaluation | Held-out production datasets, trained domain models |
| 4 Repository intelligence | Public GitHub and local read-only snapshots, Python AST symbols | Full repo indexing, dependency graph, commit-change correlation, private OAuth |
| 5 RAG | TF-IDF retrieval and optional local Ollama interpretation | Dense embeddings, live LLM validation, agents |
| 6 Root cause | Signature-based hypotheses, evidence, input-order timeline | Causal inference and calibrated confidence |
| 7 Fix intelligence | Diagnostic next-step suggestions | Patch generation, sandbox execution, automated fixes |
| 8 Observability | Batch analytics and health checks | OpenTelemetry, SDK/CLI, real-time distributed monitoring |
| 9 Evaluation/security | Automated tests and controlled failure benchmark | Independent pentest, held-out evaluation, load tests |
| 10 Release | Local MVP ZIP, docs, setup, CI and screenshots | Public GitHub release, video, production deployment |

This MVP is an honest working subset, not the entire ten-phase enterprise roadmap. Focus on reproducing the demo and explaining the model/evidence pipeline in interviews before adding further features.

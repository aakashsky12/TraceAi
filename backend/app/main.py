from fastapi import FastAPI, Response, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from app.api import auth, workspaces, intelligence
from app.core.db import engine
from app.core.cache import cache

app = FastAPI(title="TraceAI", version="0.2.0", description="TraceAI incident investigation MVP")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(workspaces.router, prefix="/api/v1")
app.include_router(intelligence.router, prefix="/api/v1")

@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # Never echo submitted passwords, source or logs in a validation error.
    return JSONResponse(status_code=422, content={"detail":[{"loc":list(e["loc"]),"msg":e["msg"]} for e in exc.errors()]})

@app.middleware("http")
async def security_headers(request, call_next):
    if request.method == "POST":
        try:
            if int(request.headers.get("content-length","0")) > 2_500_000:
                return JSONResponse(status_code=413,content={"detail":"Request exceeds 2.5 MB"})
        except ValueError:
            return JSONResponse(status_code=400,content={"detail":"Invalid Content-Length"})
    result = await call_next(request)
    result.headers["X-Content-Type-Options"] = "nosniff"
    result.headers["X-Frame-Options"] = "DENY"
    result.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"):
        result.headers["Cache-Control"] = "no-store"
    return result

@app.get("/api/v1/health")
def health():
    return {"status": "ok", "version": "0.2.0"}

@app.get("/api/v1/ready")
def ready(response: Response):
    checks = {"database": False, "redis": False, "pgvector": False}
    try:
        with engine().connect() as conn:
            conn.execute(text("SELECT 1"))
            checks["database"] = conn.dialect.name == "postgresql"
            if conn.dialect.name == "postgresql":
                checks["pgvector"] = bool(conn.scalar(text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname='vector')")))
    except Exception:
        pass
    try:
        checks["redis"] = bool(cache().ping())
    except Exception:
        pass
    ok = all(checks.values())
    response.status_code = 200 if ok else 503
    return {"status": "ready" if ok else "degraded", "checks": checks}

"""MORE360 API."""
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text

from .api import assistant, auth, departments, finance, imports, overview, performance, prioritization, projects, records, reports, resources, scenarios, settings, tasks
from .core.config import get_settings
from .core.db import engine

log = logging.getLogger("more360")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    s = get_settings()
    job = None
    if s.scheduler_enabled:
        from .services.automation import run_all

        async def loop():
            while True:
                try:
                    await asyncio.to_thread(run_all)
                except Exception:
                    log.exception("Scheduled automation run failed")
                await asyncio.sleep(s.scheduler_interval_minutes * 60)

        job = asyncio.create_task(loop())
    yield
    if job:
        job.cancel()


PUBLIC_DOCS = get_settings().app_env != "production"
app = FastAPI(title="MORE360 API", version="1.8.0", lifespan=lifespan, redoc_url=None, docs_url="/api/docs" if PUBLIC_DOCS else None, openapi_url="/api/openapi.json" if PUBLIC_DOCS else None)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.exception_handler(RequestValidationError)
async def readable_validation(_request: Request, exc: RequestValidationError):
    parts = []
    for e in exc.errors():
        name = str(e["loc"][-1]).removesuffix("_id").replace("_", " ").capitalize()
        parts.append(f"{name}: " + ("required" if e["type"] == "missing" else str(e["msg"]).lower()))
    return JSONResponse({"detail": "; ".join(parts), "errors": jsonable_encoder(exc.errors(), exclude={"ctx", "input", "url"})}, status_code=422)


@app.get("/api/health")
def health():
    with engine.connect() as c:
        c.execute(text("SELECT 1"))
    return {"status": "ok"}


for module in (auth, records, projects, tasks, resources, overview, prioritization, finance, performance, scenarios, departments, assistant, reports, imports, settings):
    app.include_router(module.router, prefix="/api")

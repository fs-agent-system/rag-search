from __future__ import annotations

import logging
import time
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import settings
from .logging_config import configure_logging
from .metrics import record_request, render_prometheus
from .routers import admin, health, index, search, translate

logger = logging.getLogger("rag_api")


def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI(title="Hermes RAG API", version=settings.app_version, debug=False)

    @app.middleware("http")
    async def safe_errors_and_access_logs(request: Request, call_next):
        started = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        except StarletteHTTPException as exc:
            status_code = exc.status_code
            raise
        except Exception as exc:
            logger.exception(
                "request_failed",
                extra={"method": request.method, "path": request.url.path, "status_code": status_code, "duration_ms": round((time.perf_counter() - started) * 1000, 2)},
            )
            return JSONResponse(status_code=500, content={"error": {"code": "internal_error", "message": "Internal server error", "request_id": f"req_{uuid4().hex}"}})
        finally:
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            record_request(request.method, request.url.path, status_code)
            logger.info("request", extra={"method": request.method, "path": request.url.path, "status_code": status_code, "duration_ms": duration_ms})

    @app.get("/metrics", include_in_schema=False)
    def metrics() -> Response:
        return Response(render_prometheus(), media_type="text/plain; version=0.0.4; charset=utf-8")

    app.include_router(health.router)
    app.include_router(index.router)
    app.include_router(search.router)
    app.include_router(translate.router)
    app.include_router(admin.router)
    return app


app = create_app()

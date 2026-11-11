"""FastAPI application entrypoint.

Creates the app, installs CORS (restricted to configured origins, never ``*``)
and the uniform error handlers, and exposes ``GET /health``.

Versioned routers (auth, albaranes, scan) are wired in as their modules land;
only ``/health`` is available in the Phase 2 skeleton.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.errors import install_error_handlers

settings = get_settings()

app = FastAPI(title="FactuScan API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

install_error_handlers(app)
app.include_router(api_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}

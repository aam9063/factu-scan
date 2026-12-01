"""FastAPI application entrypoint.

Creates the app, installs CORS (restricted to configured origins, never ``*``)
and the uniform error handlers, and exposes ``GET /health``.

Versioned routers live in ``app/api/v1`` and are aggregated by ``router.py``.
The ``main()`` function backs the ``factuscan-backend`` console script declared
in ``pyproject.toml`` and is what the container runs in production.
"""

import os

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


def main() -> None:
    """Run the API with uvicorn (console script and container entrypoint)."""
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
    )

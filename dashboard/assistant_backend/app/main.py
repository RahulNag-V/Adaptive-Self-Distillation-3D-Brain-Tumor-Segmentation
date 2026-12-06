"""FastAPI application entrypoint with CORS, size-limit middleware, and privacy-safe logging."""

from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import routes as v1_routes
from app.core.config import get_settings

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("neuro-ai-assistant")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Warm up local RAG index once at startup so warm queries are sub-second
    try:
        v1_routes._retriever.ensure_vector_index()
    except Exception as exc:
        logger.warning("RAG warmup skipped: %s", type(exc).__name__)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Neuro AI Assistant API",
        version=settings.app_version,
        description=(
            "Domain-restricted, patient-aware medical research chatbot API for "
            "Neuro Resonence AI. Read-only report assistance with Gemini primary, "
            "Groq fallback, and local deterministic/RAG fallback."
        ),
        docs_url=None if settings.app_env == "production" else "/docs",
        redoc_url=None if settings.app_env == "production" else "/redoc",
        openapi_url=None if settings.app_env == "production" else "/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Dev-User-Id"],
    )

    @app.middleware("http")
    async def limit_request_size(request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > settings.max_request_size_bytes:
            return JSONResponse(
                status_code=413,
                content={"detail": "Request payload exceeds maximum allowed size."},
            )
        return await call_next(request)

    app.include_router(v1_routes.router)
    return app


app = create_app()

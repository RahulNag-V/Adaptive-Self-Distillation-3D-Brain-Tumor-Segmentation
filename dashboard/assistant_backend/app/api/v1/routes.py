"""Versioned v1 REST & SSE API endpoints for Neuro AI Assistant."""

import json
from typing import Optional
from fastapi import APIRouter, Depends, Request
from sse_starlette.sse import EventSourceResponse

from app.core.config import Settings, get_settings
from app.rag.retriever import KnowledgeRetriever
from app.schemas.chat import ChatRequest, ChatResponse, SessionResetRequest, SuggestionsResponse
from app.security.auth import UserContext, get_current_user
from app.security.rate_limit import RateLimiter
from app.services.chat_orchestrator import ChatOrchestrator
from app.services.report_service import ReportService
from app.services.session_store import SessionStore

router = APIRouter(prefix="/api/v1", tags=["Neuro AI Assistant v1"])

# Singleton services initialized lazily via app state or module helpers
_settings = get_settings()
_rate_limiter = RateLimiter(max_requests=_settings.rate_limit_requests_per_minute, window_seconds=60)
_report_service = ReportService(_settings)
_retriever = KnowledgeRetriever(_settings)
_sessions = SessionStore(ttl_minutes=_settings.session_ttl_minutes)
_orchestrator = ChatOrchestrator(_settings, _report_service, _retriever, _sessions)


def get_orchestrator() -> ChatOrchestrator:
    return _orchestrator


@router.get("/health")
async def health_check() -> dict:
    """Liveness check (never exposes secrets or patient info)."""
    return {"status": "ok", "service": "neuro-ai-assistant", "version": _settings.app_version}


@router.get("/ready")
async def readiness_check(settings: Settings = Depends(get_settings)) -> dict:
    """Readiness & provider availability check without exposing keys."""
    return {
        "status": "ready",
        "providers": {
            "gemini_configured": bool(settings.gemini_api_key.strip()),
            "gemini_model": settings.gemini_model,
            "groq_configured": bool(settings.groq_api_key.strip()),
            "groq_model": settings.groq_model,
            "local_fallback": True,
        },
        "knowledge_chunks": len(_retriever.chunks),
        "dev_auth_adapter_enabled": settings.enable_dev_auth_adapter and settings.app_env != "production",
    }


@router.get("/sources")
async def list_sources() -> dict:
    """Return curated knowledge base source metadata."""
    return {"sources": _retriever.sources_meta}


@router.get("/reports")
async def list_reports(user: UserContext = Depends(get_current_user)) -> dict:
    """List synthetic/authorized cases accessible to the current user."""
    return {"cases": _report_service.list_accessible_cases(user), "authenticated": user.is_authenticated}


@router.get("/reports/{case_id}")
async def get_report(case_id: str, user: UserContext = Depends(get_current_user)) -> dict:
    """Retrieve a single authorized patient report."""
    report = _report_service.get_authorized_report(case_id, user)
    return {"report": report.model_dump()}


@router.get("/suggestions", response_model=SuggestionsResponse)
async def get_suggestions(
    case_id: Optional[str] = None,
    user: UserContext = Depends(get_current_user),
    orchestrator: ChatOrchestrator = Depends(get_orchestrator),
) -> SuggestionsResponse:
    """Return context-aware greeting and suggested starter questions."""
    return orchestrator.get_suggestions(case_id, user)


@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(
    request: Request,
    payload: ChatRequest,
    user: UserContext = Depends(get_current_user),
    orchestrator: ChatOrchestrator = Depends(get_orchestrator),
) -> ChatResponse:
    """Synchronous structured chat endpoint."""
    client_key = f"{user.user_id}:{request.client.host if request.client else 'unknown'}"
    _rate_limiter.check(client_key)
    return await orchestrator.handle_chat(payload, user)


@router.post("/chat/stream")
async def chat_stream_endpoint(
    request: Request,
    payload: ChatRequest,
    user: UserContext = Depends(get_current_user),
    orchestrator: ChatOrchestrator = Depends(get_orchestrator),
) -> EventSourceResponse:
    """Server-Sent Events (SSE) streaming chat endpoint."""
    client_key = f"{user.user_id}:{request.client.host if request.client else 'unknown'}"
    _rate_limiter.check(client_key)

    async def event_generator():
        expected_case = payload.case_id
        async for evt in orchestrator.stream_chat(payload, user):
            if await request.is_disconnected():
                break
            # Prevent stale patient context if session's active case changed mid-stream
            if payload.session_id and payload.session_id in _sessions._sessions:
                if _sessions._sessions[payload.session_id].case_id != expected_case and expected_case is not None:
                    break
            yield {
                "event": evt["event"],
                "data": json.dumps(evt["data"]),
            }

    return EventSourceResponse(event_generator())


@router.post("/sessions/reset")
async def reset_session(
    payload: SessionResetRequest,
    user: UserContext = Depends(get_current_user),
) -> dict:
    """Clear conversation memory for a session (New Chat)."""
    _sessions.reset_session(payload.session_id, user.user_id, payload.case_id)
    _report_service.invalidate_cache(user_id=user.user_id)
    return {"status": "reset", "session_id": payload.session_id}


@router.post("/sessions/signout")
async def signout_sessions(user: UserContext = Depends(get_current_user)) -> dict:
    """Clear all temporary sessions owned by the current user on sign-out."""
    cleared = _sessions.clear_user_sessions(user.user_id)
    _report_service.invalidate_cache(user_id=user.user_id)
    return {"status": "cleared", "sessions_cleared": cleared}


@router.post("/sessions/clear-case")
async def clear_case_context(
    payload: SessionResetRequest,
    user: UserContext = Depends(get_current_user),
) -> dict:
    """Immediately clear patient-specific context when case closes, resets, or analysis fails."""
    _sessions.reset_session(payload.session_id, user.user_id, case_id="")
    _report_service.invalidate_cache(user_id=user.user_id)
    return {"status": "case_cleared", "session_id": payload.session_id}

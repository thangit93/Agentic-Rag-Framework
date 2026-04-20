"""
app/api/v1/chat.py
───────────────────
Chat router — the primary AI interaction endpoint.

Routes
------
POST /api/v1/chat
    Accepts a :class:`~app.schemas.chat.ChatRequest`, runs the LangChain
    Agent, and returns a :class:`~app.schemas.chat.ChatResponse`.
    Protected by the ``get_current_user`` dependency which returns an
    :class:`~app.core.auth_context.AuthContext`.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.core.auth_context import AuthContext
from app.core.security import get_current_user
from app.infrastructure.logger import logger
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.agent_service import run_agent

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post(
    "",
    response_model=ChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Send a message to the AI agent",
    description=(
        "Accepts a user message and session ID. "
        "The LangChain agent uses Redis for short-term memory and the "
        "LlamaIndex RAG tool for internal knowledge retrieval. "
        "Document access is filtered based on the authenticated user's "
        "roles and permissions."
    ),
)
async def chat(
    payload: ChatRequest,
    request: Request,
    auth: AuthContext = Depends(get_current_user),
) -> ChatResponse:
    """Handle a single conversational turn.

    Parameters
    ----------
    payload:
        Validated request body containing ``session_id`` and ``message``.
    request:
        The raw FastAPI ``Request`` object (used to read ``trace_id``
        injected by the MonitorMiddleware).
    auth:
        Authenticated user context (from SSO JWT or legacy API key).
    """
    trace_id: str | None = getattr(request.state, "trace_id", None)

    logger.info(
        "Chat request | trace_id={trace_id} | session_id={sid} | user={uid}",
        trace_id=trace_id,
        sid=payload.session_id,
        uid=auth.user_id,
    )

    try:
        answer = await run_agent(
            session_id=payload.session_id,
            user_message=payload.message,
            auth=auth,
        )
    except Exception as exc:
        logger.exception(
            "Agent error | trace_id={trace_id} | error={err}",
            trace_id=trace_id,
            err=exc,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while processing your request.",
        ) from exc

    return ChatResponse(
        session_id=payload.session_id,
        answer=answer,
        trace_id=trace_id,
        user_id=auth.user_id,
    )

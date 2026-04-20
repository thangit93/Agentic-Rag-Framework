"""
app/tools/rag_tool.py
──────────────────────
Adapter Layer — converts the LlamaIndex QueryEngine into a LangChain Tool.

The ``internal_knowledge_base`` tool is the single bridge between the
LangChain Agent (orchestrator) and the LlamaIndex RAG engine (retriever).

Design
------
* When an ``AuthContext`` is available, the query engine is built with
  metadata filters so only documents the user can access are returned.
* The tool is created per-request when auth-aware, or cached when not.
"""

from __future__ import annotations

from typing import Optional

from langchain.tools import Tool

from app.core.auth_context import AuthContext
from app.infrastructure.logger import logger
from app.services.rag_service import setup_query_engine


def _make_query_fn(auth: Optional[AuthContext] = None):
    """Return a closure that queries the RAG engine with optional auth."""

    def _query(question: str) -> str:
        logger.debug("RAG Tool invoked | question={q}", q=question)
        engine = setup_query_engine(auth_context=auth)
        response = engine.query(question)
        answer: str = str(response)
        logger.debug("RAG Tool response | answer={a}", a=answer[:200])
        return answer

    return _query


def get_rag_tool(auth: Optional[AuthContext] = None) -> Tool:
    """Return the ``internal_knowledge_base`` LangChain Tool.

    Parameters
    ----------
    auth:
        When provided, the RAG query engine will filter results
        based on the user's roles and permissions.

    Returns
    -------
    Tool
        A :class:`langchain.tools.Tool` wrapping the LlamaIndex query engine.
    """
    tool = Tool(
        name="internal_knowledge_base",
        func=_make_query_fn(auth),
        description=(
            "Searches the internal knowledge base (company documents, policies, "
            "FAQs, etc.) to retrieve relevant information. "
            "Use this tool FIRST whenever the user asks about internal data or "
            "company-specific information. "
            "Input: a concise question or search query string."
        ),
    )
    logger.info("LangChain Tool 'internal_knowledge_base' registered.")
    return tool

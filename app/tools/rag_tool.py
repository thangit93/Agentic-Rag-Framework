"""
app/tools/rag_tool.py
──────────────────────
Adapter Layer — converts the LlamaIndex QueryEngine into a LangChain Tool.

The ``internal_knowledge_base`` tool is the single bridge between the
LangChain Agent (orchestrator) and the LlamaIndex RAG engine (retriever).

Design
------
* The tool is created once and cached so the query engine is not
  re-initialised on every agent invocation.
* The ``func`` callable is synchronous; FastAPI's threadpool handles it.
"""

from __future__ import annotations

from functools import lru_cache

from langchain.tools import Tool

from app.infrastructure.logger import logger
from app.services.rag_service import setup_query_engine


def _query_knowledge_base(question: str) -> str:
    """Query the LlamaIndex engine and return its string response.

    This is the callable that LangChain will invoke when the agent
    decides to use the ``internal_knowledge_base`` tool.

    Parameters
    ----------
    question:
        The natural-language query forwarded by the agent.

    Returns
    -------
    str
        The answer produced by the LlamaIndex query engine.
    """
    logger.debug("RAG Tool invoked | question={q}", q=question)
    engine = setup_query_engine()
    response = engine.query(question)
    answer: str = str(response)
    logger.debug("RAG Tool response | answer={a}", a=answer[:200])
    return answer


@lru_cache(maxsize=1)
def get_rag_tool() -> Tool:
    """Return the ``internal_knowledge_base`` LangChain Tool (cached singleton).

    Returns
    -------
    Tool
        A :class:`langchain.tools.Tool` wrapping the LlamaIndex query engine.
    """
    tool = Tool(
        name="internal_knowledge_base",
        func=_query_knowledge_base,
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

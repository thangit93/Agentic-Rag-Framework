"""
app/services/rag_service.py
────────────────────────────
RAG Layer — LlamaIndex integration.

Responsibilities
----------------
* Load raw documents from the configured ``DATA_DIR``.
* Build (or reload) a ``VectorStoreIndex`` over those documents using
  OpenAI embeddings.
* Expose a ``setup_query_engine()`` factory that returns a ready-to-use
  LlamaIndex ``QueryEngine``.

Design notes
------------
* The index is built once and cached as a module-level singleton.
  Call ``invalidate_index()`` to force a rebuild (e.g. after re-indexing).
* The ``VectorStoreIndex`` defaults to an in-memory ``SimpleVectorStore``.
  To use Qdrant/Milvus, replace ``get_vector_store()`` in vectordb.py.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from llama_index.core import (
    Settings as LlamaSettings,
    SimpleDirectoryReader,
    StorageContext,
    VectorStoreIndex,
)
from llama_index.core.base.base_query_engine import BaseQueryEngine

from app.core.config import get_settings
from app.core.llm_factory import get_llama_embedding, get_llama_llm
from app.infrastructure.logger import logger
from app.infrastructure.vectordb import get_vector_store

# ---------------------------------------------------------------------------
# Module-level index cache
# ---------------------------------------------------------------------------

_index_cache: Optional[VectorStoreIndex] = None


def _configure_llama_settings() -> None:
    """Point LlamaIndex at the models resolved from our Core LLM Factory."""
    LlamaSettings.llm = get_llama_llm()
    LlamaSettings.embed_model = get_llama_embedding()


def _load_or_create_index(data_dir: Path) -> VectorStoreIndex:
    """Load documents from *data_dir* and build a ``VectorStoreIndex``."""
    global _index_cache

    if _index_cache is not None:
        logger.debug("RAG: returning cached VectorStoreIndex.")
        return _index_cache

    _configure_llama_settings()

    vector_store = get_vector_store()  # None → in-memory

    if not data_dir.exists() or not any(data_dir.iterdir()):
        logger.warning(
            "RAG: data directory is empty or missing | path={path}. "
            "Creating an empty index.",
            path=data_dir,
        )
        storage_context = (
            StorageContext.from_defaults(vector_store=vector_store)
            if vector_store
            else StorageContext.from_defaults()
        )
        _index_cache = VectorStoreIndex(
            nodes=[],
            storage_context=storage_context,
        )
        return _index_cache

    logger.info("RAG: loading documents from {path}", path=data_dir)
    documents = SimpleDirectoryReader(str(data_dir), recursive=True).load_data()
    logger.info("RAG: loaded {count} document(s).", count=len(documents))

    storage_context = (
        StorageContext.from_defaults(vector_store=vector_store)
        if vector_store
        else StorageContext.from_defaults()
    )
    _index_cache = VectorStoreIndex.from_documents(
        documents,
        storage_context=storage_context,
        show_progress=True,
    )
    logger.info("RAG: VectorStoreIndex built successfully.")
    return _index_cache


def setup_query_engine(data_dir: Optional[Path] = None) -> BaseQueryEngine:
    """Return a configured LlamaIndex query engine.

    Parameters
    ----------
    data_dir:
        Directory containing raw source documents.  Defaults to
        ``settings.data_dir`` when not provided.

    Returns
    -------
    BaseQueryEngine
        A LlamaIndex query engine ready to answer questions.
    """
    resolved_dir = data_dir or get_settings().data_dir
    index = _load_or_create_index(resolved_dir)
    query_engine = index.as_query_engine(
        similarity_top_k=5,
        streaming=False,
    )
    logger.info("RAG: query engine initialised.")
    return query_engine


def invalidate_index() -> None:
    """Clear the cached index so the next call rebuilds it from disk."""
    global _index_cache
    _index_cache = None
    logger.info("RAG: index cache invalidated.")


def reindex(data_dir: Optional[Path] = None) -> int:
    """Force a full re-index and return the number of indexed documents.

    Parameters
    ----------
    data_dir:
        Directory to ingest.  Falls back to ``settings.data_dir``.

    Returns
    -------
    int
        Number of documents indexed.
    """
    invalidate_index()
    resolved_dir = data_dir or get_settings().data_dir
    index = _load_or_create_index(resolved_dir)
    # Docstore holds the raw nodes; use it as a proxy for document count.
    doc_count = len(list(index.docstore.docs.values()))
    logger.info("RAG: re-indexed {count} document(s).", count=doc_count)
    return doc_count

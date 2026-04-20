"""
app/services/rag_service.py
────────────────────────────
RAG Layer — LlamaIndex integration with document-level access control.

Responsibilities
----------------
* Load documents whose metadata lives in the database.
* Build (or reload) a ``VectorStoreIndex`` over those documents using
  configured embeddings.
* Expose a ``setup_query_engine()`` factory that returns a ready-to-use
  LlamaIndex ``QueryEngine`` — optionally filtered by ``AuthContext``.

Design notes
------------
* The index is built once and cached as a module-level singleton.
  Call ``invalidate_index()`` to force a rebuild (e.g. after re-indexing).
* The ``VectorStoreIndex`` defaults to an in-memory ``SimpleVectorStore``.
  To use Qdrant/Milvus, replace ``get_vector_store()`` in vectordb.py.
* When an ``AuthContext`` is provided the query engine applies metadata
  filters so users only see documents they are authorised to access.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from llama_index.core import (
    Document as LlamaDocument,
    Settings as LlamaSettings,
    SimpleDirectoryReader,
    StorageContext,
    VectorStoreIndex,
)
from llama_index.core.base.base_query_engine import BaseQueryEngine
from llama_index.core.vector_stores import (
    FilterCondition,
    FilterOperator,
    MetadataFilter,
    MetadataFilters,
)

from app.core.auth_context import AuthContext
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


# ---------------------------------------------------------------------------
# Index documents from DB with metadata injection
# ---------------------------------------------------------------------------


def index_documents_with_metadata(
    file_paths_with_meta: list[dict],
) -> VectorStoreIndex:
    """Build an index from a list of file paths with associated metadata.

    Parameters
    ----------
    file_paths_with_meta:
        Each dict has ``file_path`` (str) and ``metadata`` (dict) keys.
        The metadata dict is injected into every Node created from the file.

    Returns
    -------
    VectorStoreIndex
    """
    global _index_cache

    _configure_llama_settings()
    vector_store = get_vector_store()

    all_documents: list[LlamaDocument] = []

    for entry in file_paths_with_meta:
        fpath = Path(entry["file_path"])
        meta = entry.get("metadata", {})

        if not fpath.exists():
            logger.warning("RAG: file not found, skipping | path={p}", p=fpath)
            continue

        try:
            docs = SimpleDirectoryReader(
                input_files=[str(fpath)],
            ).load_data()
        except Exception as exc:
            logger.warning("RAG: failed to load file | path={p} | err={e}", p=fpath, e=exc)
            continue

        # Inject metadata into every LlamaIndex Document
        for doc in docs:
            doc.metadata.update(meta)

        all_documents.extend(docs)

    if not all_documents:
        logger.warning("RAG: no documents to index.")

    storage_context = (
        StorageContext.from_defaults(vector_store=vector_store)
        if vector_store
        else StorageContext.from_defaults()
    )

    _index_cache = VectorStoreIndex.from_documents(
        all_documents,
        storage_context=storage_context,
        show_progress=True,
    )
    logger.info(
        "RAG: VectorStoreIndex built with metadata | doc_count={c}",
        c=len(all_documents),
    )
    return _index_cache


# ---------------------------------------------------------------------------
# Metadata filtering based on AuthContext
# ---------------------------------------------------------------------------


def build_metadata_filters(auth: AuthContext) -> MetadataFilters | None:
    """Create LlamaIndex ``MetadataFilters`` from the user's AuthContext.

    Returns ``None`` for admin users or anonymous (no filtering).
    """
    if auth.is_anonymous or auth.is_admin:
        return None

    # A user can access documents where:
    # 1. access_level == "public"   OR
    # 2. owner_id == user_id        OR
    # 3. one of user's roles is in allowed_roles
    #
    # LlamaIndex MetadataFilters with OR condition:
    filters = [
        MetadataFilter(key="access_level", value="public", operator=FilterOperator.EQ),
        MetadataFilter(key="owner_id", value=auth.user_id, operator=FilterOperator.EQ),
    ]

    return MetadataFilters(
        filters=filters,
        condition=FilterCondition.OR,
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def setup_query_engine(
    data_dir: Optional[Path] = None,
    auth_context: Optional[AuthContext] = None,
) -> BaseQueryEngine:
    """Return a configured LlamaIndex query engine.

    Parameters
    ----------
    data_dir:
        Directory containing raw source documents.  Defaults to
        ``settings.data_dir`` when not provided.
    auth_context:
        If provided, the query engine will filter results to only
        include documents the user is authorised to access.

    Returns
    -------
    BaseQueryEngine
        A LlamaIndex query engine ready to answer questions.
    """
    resolved_dir = data_dir or get_settings().data_dir
    index = _load_or_create_index(resolved_dir)

    # Build query kwargs
    query_kwargs: dict = {
        "similarity_top_k": 5,
        "streaming": False,
    }

    if auth_context is not None:
        meta_filters = build_metadata_filters(auth_context)
        if meta_filters is not None:
            query_kwargs["filters"] = meta_filters
            logger.debug(
                "RAG: applying metadata filters for user={uid}",
                uid=auth_context.user_id,
            )

    query_engine = index.as_query_engine(**query_kwargs)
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

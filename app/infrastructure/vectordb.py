"""
app/infrastructure/vectordb.py
────────────────────────────────
Placeholder for a production VectorDB connection wrapper
(e.g. Qdrant, Milvus, Weaviate).

For the initial boilerplate the RAG layer uses LlamaIndex's in-memory
``VectorStoreIndex``, so this file is intentionally minimal – it exposes
the ``get_vector_store()`` hook that ``rag_service.py`` calls.

When you are ready to switch to a persistent store, replace the body of
``get_vector_store()`` with the appropriate LlamaIndex integration.

Example (Qdrant)
----------------
    from llama_index.vector_stores.qdrant import QdrantVectorStore
    from qdrant_client import QdrantClient

    client = QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key)
    return QdrantVectorStore(client=client, collection_name="knowledge_base")
"""

from __future__ import annotations

from typing import Optional

from llama_index.core.vector_stores.types import BasePydanticVectorStore

from app.infrastructure.logger import logger


def get_vector_store() -> Optional[BasePydanticVectorStore]:
    """Return a configured LlamaIndex VectorStore, or ``None`` for in-memory.

    Returning ``None`` signals to :func:`~app.services.rag_service.setup_query_engine`
    that it should fall back to the default in-memory ``SimpleVectorStore``.
    """
    logger.debug(
        "VectorStore: using in-memory SimpleVectorStore (no external DB configured)."
    )
    return None

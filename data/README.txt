Place your source documents here (PDF, TXT, Markdown, CSV…).

LlamaIndex will recursively scan this directory at startup and index
all supported files into the VectorStoreIndex.

To trigger a live re-index without restarting the server, call:

    POST /api/v1/admin/reindex
    X-API-KEY: <your-key>

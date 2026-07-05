import logging

import chromadb

from app.config import get_settings

logger = logging.getLogger(__name__)

_client = None


async def get_chroma_client():
    global _client
    if _client is None:
        cfg = get_settings().vector_store
        logger.info("Connecting to ChromaDB at %s:%s", cfg.host, cfg.port)
        _client = await chromadb.AsyncHttpClient(host=cfg.host, port=cfg.port)
    return _client


async def get_collection():
    cfg = get_settings().vector_store
    client = await get_chroma_client()
    return await client.get_or_create_collection(
        name=cfg.collection,
        metadata={"hnsw:space": "cosine"},
    )

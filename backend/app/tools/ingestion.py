import hashlib
import logging
from dataclasses import dataclass, field

from app.services.chroma import get_collection
from app.services.embeddings import embed_texts

logger = logging.getLogger(__name__)

_CHUNK_SIZE = 512      # characters
_CHUNK_OVERLAP = 64


@dataclass
class Document:
    content: str
    url: str = ""
    title: str = ""
    source_type: str = "web"   # web | upload | report
    metadata: dict = field(default_factory=dict)


async def ingest_documents(documents: list[Document]) -> int:
    """
    Chunk, embed, and upsert documents into ChromaDB.
    Returns the number of chunks stored.
    """
    if not documents:
        return 0

    chunks, ids, metadatas = [], [], []

    for doc in documents:
        for chunk in _chunk_text(doc.content):
            chunk_id = _stable_id(doc.url, chunk)
            chunks.append(chunk)
            ids.append(chunk_id)
            metadatas.append({
                "url": doc.url,
                "title": doc.title,
                "source_type": doc.source_type,
                **doc.metadata,
            })

    embeddings = embed_texts(chunks)
    collection = await get_collection()

    await collection.upsert(
        ids=ids,
        documents=chunks,
        embeddings=embeddings,
        metadatas=metadatas,
    )

    logger.info("Ingested %d chunks from %d documents", len(chunks), len(documents))
    return len(chunks)


async def ingest_search_results(results, run_id: str) -> None:
    """Convenience wrapper: ingest web search results from a research run."""
    from app.tools.search import SearchResult
    docs = [
        Document(
            content=r.snippet,
            url=r.url,
            title=r.title,
            source_type="web",
            metadata={"run_id": run_id},
        )
        for r in results
        if r.snippet
    ]
    await ingest_documents(docs)


def _chunk_text(text: str) -> list[str]:
    """Simple character-level chunker with overlap."""
    if len(text) <= _CHUNK_SIZE:
        return [text]
    chunks = []
    start = 0
    while start < len(text):
        end = start + _CHUNK_SIZE
        chunks.append(text[start:end])
        start += _CHUNK_SIZE - _CHUNK_OVERLAP
    return chunks


def _stable_id(url: str, chunk: str) -> str:
    """Deterministic chunk ID — prevents duplicate upserts."""
    return hashlib.md5(f"{url}:{chunk[:64]}".encode()).hexdigest()

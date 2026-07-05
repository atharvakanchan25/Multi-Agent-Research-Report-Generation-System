import logging
from dataclasses import dataclass

from app.services.chroma import get_collection
from app.services.embeddings import embed_query

logger = logging.getLogger(__name__)


@dataclass
class RetrievalResult:
    chunk: str
    url: str
    title: str
    source_type: str
    distance: float   # cosine distance — lower = more similar


async def vector_search(
    query: str,
    n_results: int = 5,
    source_type_filter: str | None = None,
    run_id_filter: str | None = None,
) -> list[RetrievalResult]:
    """
    Semantic search over the ChromaDB collection.
    Optionally filter by source_type or run_id metadata.
    Returns results sorted by relevance (lowest distance first).
    """
    try:
        collection = await get_collection()
        count = await collection.count()
        if count == 0:
            logger.debug("Vector store is empty, skipping retrieval")
            return []

        where: dict = {}
        if source_type_filter:
            where["source_type"] = {"$eq": source_type_filter}
        if run_id_filter:
            where["run_id"] = {"$eq": run_id_filter}

        query_embedding = embed_query(query)
        response = await collection.query(
            query_embeddings=[query_embedding],
            n_results=min(n_results, count),
            where=where if where else None,
            include=["documents", "metadatas", "distances"],
        )

        results = []
        docs = response["documents"][0]
        metas = response["metadatas"][0]
        distances = response["distances"][0]

        for doc, meta, dist in zip(docs, metas, distances):
            results.append(RetrievalResult(
                chunk=doc,
                url=meta.get("url", ""),
                title=meta.get("title", ""),
                source_type=meta.get("source_type", "unknown"),
                distance=dist,
            ))

        return results

    except Exception as exc:
        logger.warning("Vector retrieval failed: %s", exc)
        return []


def format_retrieval_for_llm(results: list[RetrievalResult]) -> str:
    if not results:
        return ""
    lines = ["[Knowledge Base Results]"]
    for i, r in enumerate(results, 1):
        lines.append(f"[KB{i}] {r.title or 'Untitled'}\nSource: {r.url}\n{r.chunk}\n")
    return "\n".join(lines)

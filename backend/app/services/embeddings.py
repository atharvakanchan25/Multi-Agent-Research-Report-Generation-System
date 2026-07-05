import logging
from functools import lru_cache

from app.config import get_settings

logger = logging.getLogger(__name__)


@lru_cache
def get_embedding_model():
    """
    Loads the sentence-transformers model once and caches it.
    Model is downloaded on first use (~90MB for all-MiniLM-L6-v2).
    """
    cfg = get_settings().embeddings
    if cfg.provider == "sentence-transformers":
        from sentence_transformers import SentenceTransformer
        logger.info("Loading embedding model: %s", cfg.model)
        return SentenceTransformer(cfg.model)
    raise ValueError(f"Unknown embeddings provider: {cfg.provider}")


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a batch of texts. Returns list of float vectors."""
    model = get_embedding_model()
    embeddings = model.encode(texts, show_progress_bar=False, convert_to_numpy=True)
    return embeddings.tolist()


def embed_query(text: str) -> list[float]:
    return embed_texts([text])[0]

import logging

from langgraph.checkpoint.memory import MemorySaver

logger = logging.getLogger(__name__)


async def get_checkpointer():
    """
    Returns a Redis checkpointer in production, falls back to in-memory.
    """
    from app.config import get_settings
    settings = get_settings()

    try:
        # langgraph-checkpoint-redis >= 0.1.0
        from langgraph.checkpoint.redis.aio import AsyncRedisSaver
        checkpointer = AsyncRedisSaver.from_conn_string(settings.redis_url)
        await checkpointer.asetup()
        logger.info("Using Redis checkpointer: %s", settings.redis_url)
        return checkpointer
    except ImportError:
        pass
    except Exception as exc:
        logger.warning("Redis checkpointer unavailable (%s), falling back to MemorySaver", exc)

    logger.info("Using in-memory checkpointer")
    return MemorySaver()

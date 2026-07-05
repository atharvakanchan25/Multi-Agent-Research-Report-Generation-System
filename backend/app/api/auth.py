from fastapi import HTTPException, Query, Security
from fastapi.security import APIKeyHeader

from app.config import get_settings

_header_scheme = APIKeyHeader(name="X-API-Key", auto_error=False)


async def require_api_key(
    header_key: str | None = Security(_header_scheme),
    api_key: str | None = Query(default=None, alias="api_key"),
) -> str:
    """
    Accepts the API key via X-API-Key header OR ?api_key= query param.
    The query param path exists solely for EventSource (SSE), which cannot
    set custom headers in the browser.
    """
    key = header_key or api_key
    expected = get_settings().api_key
    if not key or key != expected:
        raise HTTPException(status_code=401, detail="Invalid or missing API key.")
    return key

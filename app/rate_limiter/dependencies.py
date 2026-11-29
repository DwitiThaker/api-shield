from fastapi import HTTPException, Request

from app.rate_limiter.context import RateLimitContext
from app.rate_limiter.service import rate_limit_service


async def rate_limit(request: Request):
    context = RateLimitContext(
        ip_address=(
            request.client.host if request.client else "unknown"
        ),
        user_id="user_123",  # Temporary simulation
        api_key=None,        # Not implemented yet
        endpoint=request.url.path,
        user_plan="free",   # Temporary simulation
    )

    allowed, retry_after = await rate_limit_service.check_request(
        context
    )

    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={
                "Retry-After": str(retry_after),
            },
        )
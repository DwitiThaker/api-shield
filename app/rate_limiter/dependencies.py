from fastapi import HTTPException, Request, Response

from app.rate_limiter.context import RateLimitContext
from app.rate_limiter.service import rate_limit_service


async def rate_limit(request: Request, response: Response):
    context = RateLimitContext(
        ip_address=(request.client.host if request.client else "unknown"),
        user_id=getattr(request.state, "user_id", None),
        api_key=None,
        endpoint=request.url.path,
        user_plan=getattr(request.state, "user_plan", None),
    )

    allowed, retry_after, limit, remaining = await rate_limit_service.check_request(
        context
    )

    response.headers["X-RateLimit-Limit"] = str(limit)

    if remaining is not None:
        response.headers["X-RateLimit-Remaining"] = str(remaining)

    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={
                "Retry-After": str(retry_after),
                "X-RateLimit-Limit": str(limit),
                "X-RateLimit-Remaining": "0",
            },
        )

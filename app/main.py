from fastapi import FastAPI, Depends

from app.rate_limiter.dependencies import rate_limit

# Alternative algorithms explored in this project:
# from app.rate_limiter.fixed_window import FixedWindowRateLimiter
# from app.rate_limiter.sliding_window_log import SlidingWindowLogRateLimiter

# Active implementation:
# RedisFixedWindowRateLimiter is managed by RateLimitService.
# Do not instantiate another limiter here.

app = FastAPI(title="API Shield")


@app.get("/api/products", dependencies=[Depends(rate_limit)])
async def get_products():
    return {
        "success": True,
        "data": [
            {"id": 1, "name": "Product A"},
            {"id": 2, "name": "Product B"},
        ],
    }


@app.get("/api/exports", dependencies=[Depends(rate_limit)])
async def export_data():
    return {
        "success": True,
        "message": "Export completed",
    }

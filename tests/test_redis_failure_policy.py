from unittest.mock import AsyncMock, patch

import pytest
from redis.exceptions import ConnectionError

from app.rate_limiter.policies import RateLimitPolicy
from app.rate_limiter.redis_fixed_window import (
    RedisFixedWindowRateLimiter,
)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("fail_open", "expected"),
    [
        (True, (True, 0, 10, None)),
        (False, (False, 60, 10, 0)),
    ],
)
async def test_redis_failure_follows_policy(fail_open, expected):
    policy = RateLimitPolicy(
        name="test",
        limit=10,
        window_seconds=60,
        fail_open=fail_open,
    )

    limiter = RedisFixedWindowRateLimiter(policy)

    with patch.object(
        limiter,
        "increment_script",
        new=AsyncMock(side_effect=ConnectionError("Redis unavailable")),
    ):
        result = await limiter.is_allowed("test-client")

    assert result == expected

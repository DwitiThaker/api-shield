from unittest.mock import AsyncMock, patch

import pytest

from app.rate_limiter.context import RateLimitContext
from app.rate_limiter.service import RateLimitService


@pytest.mark.asyncio
async def test_authenticated_users_have_separate_rate_limits():
    service = RateLimitService()
    limiter = service.limiters["free"]

    with patch.object(
        limiter,
        "is_allowed",
        new=AsyncMock(return_value=(True, 0)),
    ) as mock_limiter:

        context = RateLimitContext(
            ip_address="192.168.1.10",
            user_id="user_101",
            api_key=None,
            endpoint="/api/items",
            user_plan="free",
        )

        await service.check_request(context)

        mock_limiter.assert_awaited_once_with("user:user_101")


@pytest.mark.asyncio
async def test_anonymous_users_are_identified_by_ip():
    service = RateLimitService()
    limiter = service.limiters["anonymous"]

    with patch.object(
        limiter,
        "is_allowed",
        new=AsyncMock(return_value=(True, 0)),
    ) as mock_limiter:

        context = RateLimitContext(
            ip_address="192.168.1.10",
            user_id=None,
            api_key=None,
            endpoint="/api/items",
            user_plan=None,
        )

        await service.check_request(context)

        mock_limiter.assert_awaited_once_with("ip:192.168.1.10")

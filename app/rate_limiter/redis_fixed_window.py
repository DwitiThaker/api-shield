import logging

from redis.exceptions import RedisError

from app.rate_limiter.redis_client import redis_client
from app.rate_limiter.policies import RateLimitPolicy

logger = logging.getLogger(__name__)


INCREMENT_SCRIPT = """

local count = redis.call('INCR', KEYS[1])

if count == 1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end

local ttl = redis.call('TTL', KEYS[1])

return {count, ttl}
"""


class RedisFixedWindowRateLimiter:
    def __init__(self, policy: RateLimitPolicy):
        self.policy = policy
        self.limit = policy.limit
        self.window_seconds = policy.window_seconds
        self.fail_open = policy.fail_open

        self.increment_script = redis_client.register_script(INCREMENT_SCRIPT)

    async def is_allowed(
        self,
        client_id: str,
    ) -> tuple[bool, int, int, int | None]:
        key = f"rate_limit:{self.policy.name}:{client_id}"

        try:
            count, ttl = await self.increment_script(
                keys=[key],
                args=[self.window_seconds],
            )

            allowed = count <= self.limit
            remaining = max(self.limit - count, 0)

            return (
                allowed,
                0 if allowed else max(ttl, 0),
                self.limit,
                remaining,
            )

        except RedisError:
            logger.exception(
                "Redis rate-limit check failed for policy '%s'",
                self.policy.name,
            )

            if self.fail_open:
                return True, 0, self.limit, None

            return False, self.window_seconds, self.limit, 0

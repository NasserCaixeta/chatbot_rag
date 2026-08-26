from redis.asyncio import Redis

_INCREMENT_WITH_EXPIRY = """
local current = redis.call('INCR', KEYS[1])
if current == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
return current
"""


class RateLimiter:
    def __init__(self, redis: Redis) -> None:
        self.redis = redis

    async def allow(self, identity: str, endpoint: str, *, limit: int, window_seconds: int) -> bool:
        bucket = f"rate:{endpoint}:{identity}"
        current = int(await self.redis.eval(_INCREMENT_WITH_EXPIRY, 1, bucket, window_seconds))
        return current <= limit


from functools import lru_cache
import redis
from app.core.config import settings

@lru_cache
def cache():
    return redis.Redis.from_url(settings().redis_url, socket_connect_timeout=2, socket_timeout=2, decode_responses=True)

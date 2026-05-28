import json
import os
import hashlib
from functools import wraps

REDIS_ENABLED = os.getenv("REDIS_ENABLED", "false").lower() == "true"
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
CACHE_TTL = int(os.getenv("CACHE_TTL", "300"))

_redis_client = None


def get_redis():
    global _redis_client
    if not REDIS_ENABLED:
        return None
    if _redis_client is None:
        try:
            import redis as redis_lib
            _redis_client = redis_lib.from_url(REDIS_URL, decode_responses=True)
            _redis_client.ping()
        except Exception:
            print("Redis not available, cache disabled")
            return None
    return _redis_client


def cache_key(prefix: str, **kwargs) -> str:
    raw = json.dumps(kwargs, sort_keys=True)
    h = hashlib.md5(raw.encode()).hexdigest()[:12]
    return f"{prefix}:{h}"


def cache(prefix: str, ttl: int = CACHE_TTL):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            r = get_redis()
            if r is None:
                return func(*args, **kwargs)

            key = cache_key(prefix, **kwargs)
            cached = r.get(key)
            if cached is not None:
                return json.loads(cached)

            result = func(*args, **kwargs)

            try:
                r.setex(key, ttl, json.dumps(result, default=str))
            except Exception:
                pass

            return result
        return wrapper
    return decorator


def invalidate_prefix(prefix: str):
    r = get_redis()
    if r is None:
        return
    try:
        for key in r.scan_iter(f"{prefix}:*"):
            r.delete(key)
    except Exception:
        pass

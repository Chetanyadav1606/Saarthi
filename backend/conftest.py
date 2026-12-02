import sys

import pytest
from app.config import get_settings
from app.database import engine
from app.middleware.ratelimit import RateLimitMiddleware

_RATE_LIMIT_PREFIX = "saarthi:ratelimit:"


@pytest.fixture(autouse=True)
def reset_engine_pool():
    yield
    engine.sync_engine.pool = engine.sync_engine.pool.recreate()


def _clear_app_rate_limiter() -> None:
    """Empty the in-memory store of the real app's RateLimitMiddleware, if built."""
    main = sys.modules.get("app.main")
    if main is None:
        return
    fastapi_app = getattr(main.app, "other_asgi_app", main.app)
    node = getattr(fastapi_app, "middleware_stack", None)
    while node is not None:
        if isinstance(node, RateLimitMiddleware):
            node._requests.clear()
            return
        node = getattr(node, "app", None)


_redis_state: dict = {"checked": False, "client": None}


def _redis_for_tests():
    """Connect once per session; None when Redis is not reachable (local dev)."""
    if not _redis_state["checked"]:
        _redis_state["checked"] = True
        url = get_settings().REDIS_URL
        if url:
            try:
                import redis

                client = redis.Redis.from_url(url, socket_connect_timeout=0.3, socket_timeout=0.3)
                client.ping()
                _redis_state["client"] = client
            except Exception:
                _redis_state["client"] = None
    return _redis_state["client"]


def _clear_redis_rate_limits() -> None:
    """Delete the shared Redis sliding-window keys (CI runs a Redis service)."""
    client = _redis_for_tests()
    if client is None:
        # No Redis: the limiter is using its in-memory store instead.
        return
    keys = list(client.scan_iter(match=f"{_RATE_LIMIT_PREFIX}*", count=500))
    if keys:
        client.delete(*keys)


@pytest.fixture(autouse=True)
def reset_rate_limits():
    """Give every test a fresh request quota.

    All TestClient requests share one peer IP, so without this the limiter's
    quota carries across tests when the whole suite runs in one process and
    unrelated tests start failing with 429. Each suite already passes in its
    own process; this only restores that isolation. The limiter itself is
    still enforced and is covered by test_rate_limiter.py.
    """
    _clear_app_rate_limiter()
    _clear_redis_rate_limits()
    yield
